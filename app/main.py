"""ClaimSaathi FastAPI application."""

from __future__ import annotations

import hashlib
import hmac
import re
import secrets
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import Depends, FastAPI, File, HTTPException, Query, Request, UploadFile
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from app.calendar_ics import build_deadlines_ics
from app.checker import run_coverage_check
from app.config import Settings, get_settings
from app.doc_photo import (
    MAX_IMAGE_BYTES,
    analyze_document_photo,
    check_doc_consistency,
    detect_image_mime,
    fill_letter_gaps,
    tick_matching_checklist,
)
from app.drafter import generate_claim_pack
from app.gemini_client import GeminiCallError, GeminiClient
from app.intake import MAX_AUDIO_BYTES, detect_audio_mime, process_audio_intake, process_intake
from app.logging_utils import log_event
from app.pdf_export import build_claim_dossier_pdf
from app.policy_reader import read_policy_pdf
from app.rate_limit import IPRateLimiter
from app.rules_engine import audit_policy_health
from app.schemas import (
    CaseRecord,
    CheckRequest,
    IntakeRequest,
    IntakeTurn,
    PolicyHealthReport,
    ShareCreateResponse,
    SharedCaseView,
)
from app.static_minifier import get_minified_asset
from app.store import CaseStore
from app.tts import synthesize_hindi_summary

STATIC_DIR = Path(__file__).resolve().parent / "static"
_SHARE_TOKEN_RE = re.compile(r"^[A-Za-z0-9_-]{16,64}$")

settings: Settings = get_settings()
store = CaseStore(settings)
rate_limiter = IPRateLimiter(
    max_requests=settings.rate_limit_max_requests,
    window_seconds=settings.rate_limit_window_seconds,
)

app = FastAPI(title="ClaimSaathi", version="0.2.0")
app.add_middleware(GZipMiddleware, minimum_size=500)


@app.get("/static/styles.css", include_in_schema=False)
def serve_minified_css() -> Response:
    target = STATIC_DIR / "styles.css"
    content = get_minified_asset(str(target), target.stat().st_mtime_ns, "css")
    return Response(
        content=content,
        media_type="text/css; charset=utf-8",
        headers={"Cache-Control": "public, max-age=2592000"},
    )


@app.get("/static/app.js", include_in_schema=False)
def serve_minified_js() -> Response:
    target = STATIC_DIR / "app.js"
    content = get_minified_asset(str(target), target.stat().st_mtime_ns, "js")
    return Response(
        content=content,
        media_type="application/javascript; charset=utf-8",
        headers={"Cache-Control": "public, max-age=2592000"},
    )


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
    path = request.url.path

    # Enterprise security headers
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "geolocation=(), payment=(), usb=()")
    response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    response.headers.setdefault(
        "Content-Security-Policy",
        "default-src 'self'; "
        "script-src 'self'; "
        "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
        "font-src 'self' https://fonts.gstatic.com; "
        "img-src 'self' data: blob:; "
        "media-src 'self' blob:; "
        "connect-src 'self'; "
        "frame-ancestors 'none'; "
        "base-uri 'self'; "
        "form-action 'self'",
    )

    # Differentiated caching policy
    if path.startswith("/static/") or path == "/favicon.ico":
        response.headers.setdefault("Cache-Control", "public, max-age=2592000")
    elif path == "/sw.js":
        response.headers["Cache-Control"] = "no-cache"
    elif path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"

    if not path.startswith("/static"):
        log_event(
            "http_request",
            method=request.method,
            endpoint=path,
            status_code=response.status_code,
            latency_ms=int((time.perf_counter() - start) * 1000),
        )
    return response


@app.get("/")
def serve_index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/favicon.ico", include_in_schema=False)
def serve_favicon() -> FileResponse:
    return FileResponse(STATIC_DIR / "favicon.svg", media_type="image/svg+xml")


@app.get("/robots.txt", include_in_schema=False)
def serve_robots() -> Response:
    return Response("User-agent: *\nAllow: /\n", media_type="text/plain")


@app.get("/sw.js", include_in_schema=False)
def serve_service_worker() -> FileResponse:
    return FileResponse(
        STATIC_DIR / "sw.js",
        media_type="application/javascript",
        headers={"Cache-Control": "no-cache", "Service-Worker-Allowed": "/"},
    )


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
    store.delete_summary_audio(record.case_id)
    store.save_case(record)
    return record


@app.get("/api/cases/{case_id}/draft/audio")
def get_draft_summary_audio(case_id: str, request: Request) -> Response:
    record = _get_case_or_404(case_id)
    if record.claim_file is None or not record.claim_file.owner_summary_hi:
        raise HTTPException(status_code=400, detail="Please generate the draft claim file first.")

    cached = store.get_summary_audio(record.case_id)
    if cached is not None:
        return Response(content=cached, media_type="audio/wav", headers={"X-Audio-Cache": "HIT"})

    _enforce_rate_limit(request)
    try:
        wav_bytes = synthesize_hindi_summary(
            record.claim_file.owner_summary_hi,
            case_id=record.case_id,
            settings=settings,
        )
    except GeminiCallError as exc:
        raise HTTPException(status_code=502, detail="Audio synthesis temporarily unavailable.") from exc

    store.save_summary_audio(record.case_id, wav_bytes)
    return Response(content=wav_bytes, media_type="audio/wav", headers={"X-Audio-Cache": "MISS"})


@app.get("/api/cases/{case_id}/deadlines.ics")
def download_deadlines_ics(case_id: str) -> Response:
    record = _get_case_or_404(case_id)
    if record.checks is None:
        raise HTTPException(status_code=400, detail="Please run rule checks first.")
    dated = [d for d in record.checks.deadlines if d.due_date]
    if not dated:
        raise HTTPException(status_code=400, detail="No dated deadlines available yet.")

    ics_body = build_deadlines_ics(
        dated,
        case_id=record.case_id,
        policy_number=record.policy.policy_number if record.policy else None,
    )
    return Response(
        content=ics_body,
        media_type="text/calendar; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="claimsaathi-deadlines.ics"'},
    )


@app.post("/api/cases/{case_id}/documents/photo", response_model=CaseRecord)
async def upload_document_photo(
    case_id: str,
    file: UploadFile = File(...),
    _: None = Depends(_enforce_rate_limit),
) -> CaseRecord:
    record = _get_case_or_404(case_id)
    if record.claim_file is None:
        raise HTTPException(status_code=400, detail="Please generate the draft claim file first.")

    # Process image bytes strictly in memory only; never save to GCS or disk.
    image_bytes = await file.read(MAX_IMAGE_BYTES + 1)
    if len(image_bytes) > MAX_IMAGE_BYTES:
        raise HTTPException(status_code=413, detail="Image exceeds 8 MB limit.")
    mime_type = detect_image_mime(image_bytes)
    if mime_type is None:
        raise HTTPException(status_code=400, detail="Only JPEG, PNG, or WebP images are accepted.")

    try:
        photo_facts = analyze_document_photo(
            image_bytes,
            mime_type,
            case_id=record.case_id,
            gemini=_get_gemini(),
            settings=settings,
        )
    except GeminiCallError as exc:
        raise HTTPException(status_code=502, detail="AI service temporarily unavailable.") from exc
    finally:
        del image_bytes

    record.scanned_docs.append(photo_facts)
    record.claim_file.document_checklist = tick_matching_checklist(
        record.claim_file.document_checklist, photo_facts.doc_type
    )
    record.claim_file.intimation_letter_en = fill_letter_gaps(
        record.claim_file.intimation_letter_en, photo_facts, record.intake
    )
    if record.claim_file.authority_report is not None:
        record.claim_file.authority_report.report_letter_en = fill_letter_gaps(
            record.claim_file.authority_report.report_letter_en, photo_facts, record.intake
        )
    if record.claim_file.witness_statement_hi:
        record.claim_file.witness_statement_hi = fill_letter_gaps(
            record.claim_file.witness_statement_hi, photo_facts, record.intake
        )
    if record.claim_file.accident_register_hi:
        record.claim_file.accident_register_hi = fill_letter_gaps(
            record.claim_file.accident_register_hi, photo_facts, record.intake
        )

    record.consistency_warnings = check_doc_consistency(
        record.intake, record.scanned_docs, record.intake_turns
    )
    store.save_case(record)
    log_event("doc_photo_scanned", case_id=record.case_id, status=photo_facts.doc_type)
    return record


@app.get("/api/cases/{case_id}/policy/health", response_model=PolicyHealthReport)
def get_policy_health(
    case_id: str,
    reference_date: str | None = Query(default=None),
) -> PolicyHealthReport:
    record = _get_case_or_404(case_id)
    if record.policy is None:
        raise HTTPException(status_code=400, detail="Please upload a policy PDF first.")
    return audit_policy_health(record.policy, reference_date=reference_date)


@app.post("/api/cases/{case_id}/intake/audio", response_model=CaseRecord)
async def submit_audio_intake(
    case_id: str,
    file: UploadFile = File(...),
    reference_date: str | None = Query(default=None),
    _: None = Depends(_enforce_rate_limit),
) -> CaseRecord:
    record = _get_case_or_404(case_id)
    # Process audio strictly in memory; never write to GCS or disk.
    audio_bytes = await file.read(MAX_AUDIO_BYTES + 1)
    if len(audio_bytes) > MAX_AUDIO_BYTES:
        raise HTTPException(status_code=413, detail="Audio clip exceeds 8 MB limit.")
    mime_type = detect_audio_mime(audio_bytes)
    if mime_type is None:
        raise HTTPException(
            status_code=400,
            detail="Only WebM, Ogg, WAV, MP4/M4A, or MP3 audio clips are accepted.",
        )

    try:
        intake = process_audio_intake(
            audio_bytes,
            mime_type,
            prior_intake=record.intake,
            prior_turns=record.intake_turns,
            reference_date=reference_date,
            case_id=record.case_id,
            gemini=_get_gemini(),
            settings=settings,
        )
    except GeminiCallError as exc:
        raise HTTPException(status_code=502, detail="AI service temporarily unavailable.") from exc
    finally:
        del audio_bytes

    record.intake = intake
    transcript = (intake.transcript_text or "").strip() or "[Voice clip processed]"
    record.intake_turns.append(IntakeTurn(role="owner", text=transcript))
    if intake.questions_hi:
        record.intake_turns.append(
            IntakeTurn(role="assistant", text=" | ".join(intake.questions_hi))
        )
    store.save_case(record)
    log_event("intake_audio_processed", case_id=record.case_id, status="ok")
    return record


@app.get("/api/cases/{case_id}/draft.pdf")
def download_draft_pdf(case_id: str) -> Response:
    record = _get_case_or_404(case_id)
    if record.claim_file is None:
        raise HTTPException(status_code=400, detail="Please generate the draft claim file first.")
    pdf_bytes = build_claim_dossier_pdf(record)
    log_event("draft_pdf_exported", case_id=record.case_id, status="ok")
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="claimsaathi-claim-dossier.pdf"'},
    )


def _hash_share_pin(token: str, pin: str) -> str:
    return hashlib.sha256(f"{token}:{pin}".encode("utf-8")).hexdigest()


@app.post("/api/cases/{case_id}/share", response_model=ShareCreateResponse)
def create_broker_share(
    case_id: str,
    request: Request,
    _: None = Depends(_enforce_rate_limit),
) -> ShareCreateResponse:
    record = _get_case_or_404(case_id)
    if record.policy is None and record.intake is None:
        raise HTTPException(status_code=400, detail="Add policy or incident details before sharing.")

    if record.share_token:
        store.delete_share(record.share_token)

    token = secrets.token_urlsafe(18)
    pin = f"{secrets.randbelow(10000):04d}"
    expires_at = (datetime.now(timezone.utc) + timedelta(hours=settings.ttl_hours)).isoformat()

    store.save_share(
        token,
        {
            "case_id": record.case_id,
            "pin_hash": _hash_share_pin(token, pin),
            "expires_at": expires_at,
        },
        ttl_hours=settings.ttl_hours,
    )
    record.share_token = token
    store.save_case(record)
    log_event("broker_share_created", case_id=record.case_id, status="ok")

    base_url = str(request.base_url).rstrip("/")
    return ShareCreateResponse(
        share_token=token,
        pin=pin,
        share_url=f"{base_url}/?share={token}",
        expires_at=expires_at,
    )


@app.get("/api/share/{share_token}", response_model=SharedCaseView)
def get_broker_share(
    share_token: str,
    pin: str = Query(min_length=4, max_length=6),
    _: None = Depends(_enforce_rate_limit),
) -> SharedCaseView:
    if not _SHARE_TOKEN_RE.match(share_token):
        raise HTTPException(status_code=400, detail="Invalid share token format.")

    share_doc = store.get_share(share_token)
    if not share_doc:
        raise HTTPException(status_code=404, detail="Share link expired or not found.")

    expected_hash = str(share_doc.get("pin_hash") or "")
    provided_hash = _hash_share_pin(share_token, pin.strip())
    if not expected_hash or not hmac.compare_digest(expected_hash, provided_hash):
        raise HTTPException(status_code=403, detail="Incorrect 4-digit PIN.")

    case_id = str(share_doc.get("case_id") or "")
    record = store.get_case(case_id)
    if record is None:
        store.delete_share(share_token)
        raise HTTPException(status_code=404, detail="Shared case no longer exists.")

    health = audit_policy_health(record.policy) if record.policy else None
    return SharedCaseView(
        read_only=True,
        expires_at=str(share_doc.get("expires_at") or ""),
        policy=record.policy,
        policy_health=health,
        intake=record.intake,
        checks=record.checks,
        claim_file=record.claim_file,
        consistency_warnings=record.consistency_warnings,
    )


@app.delete("/api/cases/{case_id}")
def delete_case(case_id: str) -> JSONResponse:
    cid = _validate_case_id(case_id)
    store.delete_case(cid)
    return JSONResponse({"deleted": True, "case_id": cid})
