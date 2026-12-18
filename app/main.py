"""ClaimSaathi FastAPI application."""

from __future__ import annotations

import time
import uuid
from pathlib import Path

from fastapi import Depends, FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.checker import run_coverage_check
from app.config import Settings, get_settings
from app.drafter import generate_claim_pack
from app.gemini_client import GeminiCallError, GeminiClient
from app.intake import process_intake
from app.logging_utils import log_event
from app.policy_reader import read_policy_pdf
from app.rate_limit import IPRateLimiter
from app.schemas import CaseRecord, CheckRequest, IntakeRequest, IntakeTurn
from app.store import CaseStore

STATIC_DIR = Path(__file__).resolve().parent / "static"

settings: Settings = get_settings()
store = CaseStore(settings)
rate_limiter = IPRateLimiter(
    max_requests=settings.rate_limit_max_requests,
    window_seconds=settings.rate_limit_window_seconds,
)

app = FastAPI(title="ClaimSaathi", version="0.1.0")
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


def _validate_case_id(case_id: str) -> str:
    try:
        return str(uuid.UUID(case_id, version=4))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid case_id format.") from exc


def _get_case_or_404(case_id: str) -> CaseRecord:
    cid = _validate_case_id(case_id)
    record = store.get_case(cid)
    if record is None:
        raise HTTPException(status_code=404, detail="Case session not found.")
    return record


def _enforce_rate_limit(request: Request) -> None:
    rate_limiter.check(request)


def _get_gemini() -> GeminiClient:
    return GeminiClient(settings)


@app.middleware("http")
async def privacy_access_log(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    if not request.url.path.startswith("/static"):
        log_event(
            "http_request",
            method=request.method,
            endpoint=request.url.path,
            status_code=response.status_code,
            latency_ms=int((time.perf_counter() - start) * 1000),
        )
    return response


@app.get("/")
def serve_index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/health")
@app.get("/healthz")
def healthz() -> JSONResponse:
    return JSONResponse(
        {
            "status": "ok",
            "models": {
                "fast": settings.model_fast,
                "reason": settings.model_reason,
                "fallback": settings.model_fallback,
            },
            "gemini_configured": bool(settings.gemini_api_key),
        }
    )


@app.post("/api/cases", response_model=CaseRecord)
def create_case() -> CaseRecord:
    cid = str(uuid.uuid4())
    return store.create_case(cid)


@app.get("/api/cases/{case_id}", response_model=CaseRecord)
def get_case(case_id: str) -> CaseRecord:
    return _get_case_or_404(case_id)


def _ingest_policy(record: CaseRecord, pdf_bytes: bytes) -> CaseRecord:
    if len(pdf_bytes) > settings.max_pdf_bytes:
        raise HTTPException(status_code=413, detail="PDF file exceeds 10 MB limit.")
    if not pdf_bytes.lstrip().startswith(b"%PDF-"):
        raise HTTPException(status_code=400, detail="Only valid PDF files are accepted.")

    pdf_uri = store.save_policy_pdf(record.case_id, pdf_bytes)
    try:
        policy = read_policy_pdf(
            pdf_bytes,
            case_id=record.case_id,
            gemini=_get_gemini(),
            settings=settings,
        )
    except GeminiCallError as exc:
        raise HTTPException(status_code=502, detail="AI service temporarily unavailable.") from exc

    record.pdf_uri = pdf_uri
    record.policy = policy
    store.save_case(record)
    log_event(
        "policy_parsed",
        case_id=record.case_id,
        page_count=policy.page_count,
        verified_quotes=len([e for e in policy.exclusions if e.verified])
        + (1 if policy.claim_notice_clause and policy.claim_notice_clause.verified else 0),
        unverified_quotes=policy.unverified_count,
    )
    return record


@app.post("/api/cases/{case_id}/policy", response_model=CaseRecord)
async def upload_policy(
    case_id: str,
    file: UploadFile = File(...),
    _: None = Depends(_enforce_rate_limit),
) -> CaseRecord:
    record = _get_case_or_404(case_id)
    pdf_bytes = await file.read(settings.max_pdf_bytes + 1)
    return _ingest_policy(record, pdf_bytes)


@app.post("/api/cases/{case_id}/policy/sample", response_model=CaseRecord)
def load_sample_policy(
    case_id: str,
    _: None = Depends(_enforce_rate_limit),
) -> CaseRecord:
    record = _get_case_or_404(case_id)
    # Strictly load samples/sample_policy.pdf only (never samples/real/).
    sample_path = settings.sample_policy_path
    if not sample_path.exists():
        raise HTTPException(status_code=500, detail="Sample policy file not found.")
    return _ingest_policy(record, sample_path.read_bytes())


@app.post("/api/cases/{case_id}/intake", response_model=CaseRecord)
def submit_intake(
    case_id: str,
    body: IntakeRequest,
    _: None = Depends(_enforce_rate_limit),
) -> CaseRecord:
    record = _get_case_or_404(case_id)
    try:
        intake = process_intake(
            message=body.message,
            prior_intake=record.intake,
            prior_turns=record.intake_turns,
            reference_date=body.reference_date,
            case_id=record.case_id,
            gemini=_get_gemini(),
            settings=settings,
        )
    except GeminiCallError as exc:
        raise HTTPException(status_code=502, detail="AI service temporarily unavailable.") from exc

    record.intake = intake
    record.intake_turns.append(IntakeTurn(role="owner", text=body.message.strip()))
    if intake.questions_hi:
        record.intake_turns.append(
            IntakeTurn(role="assistant", text=" | ".join(intake.questions_hi))
        )
    store.save_case(record)
    return record


@app.post("/api/cases/{case_id}/check", response_model=CaseRecord)
def run_checks(
    case_id: str,
    body: CheckRequest | None = None,
    _: None = Depends(_enforce_rate_limit),
) -> CaseRecord:
    record = _get_case_or_404(case_id)
    if record.intake is None:
        raise HTTPException(status_code=400, detail="Please submit incident details first.")

    ref_date = body.reference_date if body else None
    try:
        verdict = run_coverage_check(
            policy=record.policy,
            intake=record.intake,
            reference_date=ref_date,
            case_id=record.case_id,
            gemini=_get_gemini(),
            settings=settings,
        )
    except GeminiCallError as exc:
        raise HTTPException(status_code=502, detail="AI service temporarily unavailable.") from exc

    record.checks = verdict
    store.save_case(record)
    log_event("coverage_checked", case_id=record.case_id, verdict=verdict.coverage)
    return record


@app.post("/api/cases/{case_id}/draft", response_model=CaseRecord)
def create_draft(
    case_id: str,
    _: None = Depends(_enforce_rate_limit),
) -> CaseRecord:
    record = _get_case_or_404(case_id)
    if record.intake is None or record.checks is None:
        raise HTTPException(
            status_code=400, detail="Please complete incident intake and rule checks first."
        )

    try:
        pack = generate_claim_pack(
            policy=record.policy,
            intake=record.intake,
            checks=record.checks,
            case_id=record.case_id,
            gemini=_get_gemini(),
            settings=settings,
        )
    except GeminiCallError as exc:
        raise HTTPException(status_code=502, detail="AI service temporarily unavailable.") from exc

    record.claim_file = pack
    store.save_case(record)
    return record


@app.delete("/api/cases/{case_id}")
def delete_case(case_id: str) -> JSONResponse:
    cid = _validate_case_id(case_id)
    store.delete_case(cid)
    return JSONResponse({"deleted": True, "case_id": cid})
