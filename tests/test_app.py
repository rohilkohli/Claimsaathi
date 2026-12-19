"""Automated offline unit and FastAPI API tests for ClaimSaathi (no live Gemini calls)."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient
from google.api_core.exceptions import PermissionDenied

import app.main as main_mod
from app.calendar_ics import build_deadlines_ics
from app.checker import _verify_cited_clauses
from app.config import Settings, get_settings
from app.doc_photo import (
    check_doc_consistency,
    detect_image_mime,
    fill_letter_gaps,
    scrub_id_numbers,
    tick_matching_checklist,
)
from app.drafter import build_accident_register_hi, build_witness_statement_hi, generate_claim_pack
from app.gemini_client import GeminiCallError, GeminiClient
from app.intake import detect_audio_mime
from app.logging_utils import log_event
from app.pdf_export import build_claim_dossier_pdf
from app.pdf_verifier import verify_policy_quotes, verify_quote
from app.rate_limit import IPRateLimiter
from app.rules_engine import (
    audit_policy_health,
    check_esi_route,
    check_policy_coverage_guards,
    check_wage_and_category,
    compute_deadlines,
    list_missing_docs,
)
from app.static_minifier import minify_css, minify_js
from app.schemas import (
    AuthorityReportLLM,
    CitedClause,
    ClaimPack,
    ClaimPackLLM,
    CoverageVerdict,
    DeadlineItem,
    DocumentItem,
    EmployeeCategory,
    ExtractedDocPhoto,
    IncidentIntake,
    PolicyExtraction,
    QuotedClause,
    RuleFlag,
)
from app.store import CaseStore
from app.tts import ensure_wav_bytes


def _sample_policy_obj(unverified_count: int = 0) -> PolicyExtraction:
    return PolicyExtraction(
        insurer_name="Example Shield General Insurance Ltd (fictional)",
        policy_number="WC/2026/DEMO/00417",
        insured_name="Kanpur Precision Castings Pvt Ltd (fictional)",
        insured_address="Plot 12, Demo Industrial Area, Kanpur, Uttar Pradesh 208000",
        period_from="2026-04-01",
        period_to="2027-03-31",
        employees_covered=35,
        employee_categories=[EmployeeCategory(category="Machine operators", count=18)],
        extensions=["Medical Expenses Extension", "Occupational Disease Extension"],
        exclusions=[
            QuotedClause(
                label="(a)",
                quote="Any injury which does not result in total or partial disablement of the employee for a period exceeding three days.",
                page=3,
                verified=(unverified_count == 0),
                verification_status="verified" if unverified_count == 0 else "unverified",
            )
        ],
        claim_notice_days=7,
        claim_notice_clause=QuotedClause(
            label="5.1",
            quote="5.1 Claim notice. The Insured shall give written notice to the Company of any accident within 7 days of its occurrence.",
            page=4,
            verified=True,
            verification_status="verified",
        ),
        claim_contact="claims@exampleshield.test",
        page_count=4,
        unverified_count=unverified_count,
    )


class RulesEngineTests(unittest.TestCase):
    def test_check_esi_route(self) -> None:
        yes = check_esi_route(True)
        self.assertTrue(yes["stop_wc_flow"])
        self.assertEqual(yes["route"], "esic")
        self.assertIn("s.73(3)", yes["flag"]["source"])

        no = check_esi_route(False)
        self.assertFalse(no["stop_wc_flow"])
        self.assertEqual(no["route"], "wc")

        unk = check_esi_route(None)
        self.assertFalse(unk["stop_wc_flow"])
        self.assertEqual(unk["route"], "unknown")

    def test_waiting_period_boundaries(self) -> None:
        r3 = compute_deadlines(
            accident_date="2026-12-18",
            severity="minor",
            expected_days_off=3,
            on_premises=True,
            claim_notice_days=7,
            claim_notice_page=4,
            reference_date="2026-12-18",
        )
        self.assertTrue(r3["waiting_period_excluded"])
        self.assertTrue(any(f["code"] == "WAITING_PERIOD_EXCLUDED" and "s.74(1)" in f["source"] for f in r3["flags"]))

        r4 = compute_deadlines(
            accident_date="2026-12-18",
            severity="minor",
            expected_days_off=4,
            on_premises=True,
            claim_notice_days=7,
            claim_notice_page=4,
            reference_date="2026-12-18",
        )
        self.assertFalse(r4["waiting_period_excluded"])

    def test_serious_injury_20_day_threshold_and_death(self) -> None:
        r20 = compute_deadlines(
            accident_date="2026-12-18",
            severity="serious",
            expected_days_off=20,
            on_premises=True,
            claim_notice_days=7,
            claim_notice_page=4,
            reference_date="2026-12-18",
        )
        self.assertFalse(r20["serious_injury_rule_triggered"])
        self.assertFalse(any(f["code"] == "AUTHORITY_NOTICE_7D" for f in r20["flags"]))

        r21 = compute_deadlines(
            accident_date="2026-12-18",
            severity="serious",
            expected_days_off=21,
            on_premises=True,
            claim_notice_days=7,
            claim_notice_page=4,
            reference_date="2026-12-18",
        )
        self.assertTrue(r21["serious_injury_rule_triggered"])
        auth = [d for d in r21["deadlines"] if "s.73" in d["source"]]
        self.assertEqual(len(auth), 1)
        self.assertEqual(auth[0]["due_date"], "2026-12-25")

        r_death = compute_deadlines(
            accident_date="2026-12-18",
            severity="death",
            expected_days_off=None,
            on_premises=True,
            claim_notice_days=7,
            claim_notice_page=4,
            reference_date="2026-12-18",
        )
        self.assertTrue(r_death["serious_injury_rule_triggered"])

        r_off_premises = compute_deadlines(
            accident_date="2026-12-18",
            severity="serious",
            expected_days_off=30,
            on_premises=False,
            claim_notice_days=7,
            claim_notice_page=4,
            reference_date="2026-12-18",
        )
        self.assertFalse(any(f["code"] == "AUTHORITY_NOTICE_7D" for f in r_off_premises["flags"]))

    def test_leap_day_two_year_limitation_and_insurer_notice(self) -> None:
        res = compute_deadlines(
            accident_date="2024-02-29",
            severity="serious",
            expected_days_off=30,
            on_premises=True,
            claim_notice_days=7,
            claim_notice_page=4,
            reference_date="2024-03-01",
        )
        ins = [d for d in res["deadlines"] if "page 4" in d["source"]]
        lim = [d for d in res["deadlines"] if "s.82(1)" in d["source"]]
        self.assertEqual(ins[0]["due_date"], "2024-03-07")
        self.assertEqual(lim[0]["due_date"], "2026-02-28")

    def test_list_missing_docs_variants(self) -> None:
        esic = list_missing_docs(severity="serious", is_esic=True)
        self.assertEqual(esic["route"], "esic")
        self.assertTrue(any("Form 12" in d["doc_en"] for d in esic["documents"]))

        alc = list_missing_docs(
            severity="serious",
            is_esic=False,
            expected_days_off=30,
            on_premises=True,
            suspected_factors=["alcohol"],
        )
        self.assertEqual(alc["route"], "wc")
        self.assertTrue(any("MLC" in d["doc_en"] for d in alc["documents"]))
        self.assertTrue(any("Competent Authority" in d["doc_en"] for d in alc["documents"]))

        death = list_missing_docs(severity="death", is_esic=False, on_premises=True)
        self.assertTrue(any("Death certificate" in d["doc_en"] for d in death["documents"]))

    def test_wage_and_category_schedule_checks(self) -> None:
        cats = [
            {
                "category": "Machine operators",
                "count": 18,
                "estimated_annual_wages": "54,00,000",
                "annual_wages_amount": None,
            }
        ]
        # Average monthly wage = 54,00,000 / 18 / 12 = 25,000; 1.25x = 31,250
        ok_res = check_wage_and_category("machine operator", 31250.0, cats)
        self.assertEqual(ok_res["category_avg_monthly_wage"], 25000.0)
        self.assertEqual(ok_res["flags"], [])

        high_res = check_wage_and_category("machine operator", 31251.0, cats)
        self.assertEqual(len(high_res["flags"]), 1)
        self.assertEqual(high_res["flags"][0]["code"], "WAGE_ABOVE_SCHEDULE_AVG")
        self.assertEqual(high_res["flags"][0]["source"], "Policy schedule p.1")
        self.assertIn("घोषित वेतन से अधिक लगता है — ब्रोकर से जांच करें", high_res["flags"][0]["message_hi"])

        unmatched = check_wage_and_category("electrician", 20000.0, cats)
        self.assertEqual(len(unmatched["flags"]), 1)
        self.assertEqual(unmatched["flags"][0]["code"], "CATEGORY_NOT_IN_SCHEDULE")
        self.assertEqual(unmatched["flags"][0]["source"], "Policy schedule p.1")


class PdfVerifierTests(unittest.TestCase):
    def test_quote_verification_modes(self) -> None:
        pages = {
            1: "Policy Schedule for Example Shield General Insurance Ltd (Page 1)",
            2: "",
            3: "Section 4 - Exclusions\n(a) Any injury which does not result in total or partial\ndisable-\nment exceeding three days. “Alcohol” — excluded.",
        }
        ok, st = verify_quote(
            '(a) Any injury which does not result in total or partial disablement exceeding three days. "Alcohol" - excluded.',
            3,
            pages,
        )
        self.assertTrue(ok)
        self.assertEqual(st, "verified")

        ok_wrong_page, st_wp = verify_quote("Any injury which does not result", 1, pages)
        self.assertFalse(ok_wrong_page)
        self.assertEqual(st_wp, "unverified")

        ok_para, st_para = verify_quote("Invented paraphrased exclusion clause", 3, pages)
        self.assertFalse(ok_para)
        self.assertEqual(st_para, "unverified")

        ok_scan, st_scan = verify_quote("Anything on scanned page", 2, pages)
        self.assertFalse(ok_scan)
        self.assertEqual(st_scan, "unverified_scanned_page")

        pol = _sample_policy_obj()
        pol.exclusions.append(QuotedClause(label="(z)", quote="Fake quote", page=3))
        verified_pol = verify_policy_quotes(
            pol,
            {
                1: "Header " * 10,
                2: "Operative " * 10,
                3: "(a) Any injury which does not result in total or partial disablement of the employee for a period exceeding three days.",
                4: "5.1 Claim notice. The Insured shall give written notice to the Company of any accident within 7 days of its occurrence.",
            },
        )
        self.assertEqual(verified_pol.unverified_count, 1)
        self.assertTrue(verified_pol.exclusions[0].verified)
        self.assertFalse(verified_pol.exclusions[1].verified)

    def test_cited_clause_kinds_and_insured_address(self) -> None:
        pol = _sample_policy_obj()
        self.assertIn("Kanpur", pol.insured_address or "")
        cited = [
            CitedClause(clause="Code on Social Security, 2020, s.73", page=3, verified=False, kind="policy_quote"),
            CitedClause(clause="Policy Schedule - Employee Categories", page=None, verified=False, kind="policy_schedule"),
            CitedClause(clause="Exclusion (a)", page=3, verified=False, kind="policy_quote"),
            CitedClause(clause="Nonexistent Clause", page=9, verified=True, kind="policy_quote"),
        ]
        checked = _verify_cited_clauses(cited, pol)
        self.assertEqual(checked[0].kind, "law")
        self.assertTrue(checked[0].verified)
        self.assertIsNone(checked[0].page)
        self.assertEqual(checked[1].kind, "policy_schedule")
        self.assertTrue(checked[1].verified)
        self.assertEqual(checked[2].kind, "policy_quote")
        self.assertTrue(checked[2].verified)
        self.assertEqual(checked[3].kind, "policy_quote")
        self.assertFalse(checked[3].verified)


class GeminiClientTests(unittest.TestCase):
    def test_store_false_and_503_retry_and_fallback(self) -> None:
        base = get_settings()
        test_settings = Settings(
            gemini_api_key="test-key",
            model_fast="gemini-4-hydrogen",
            model_reason="gemini-4-neon",
            model_fallback="gemini-3.8-flash",
            google_cloud_project=base.google_cloud_project,
            bucket_name=base.bucket_name,
            rules_path=base.rules_path,
            sample_policy_path=base.sample_policy_path,
            local_store_dir=base.local_store_dir,
        )

        class Err503(Exception):
            status_code = 503

        calls: list[dict] = []

        with patch("app.gemini_client.genai.Client") as mock_genai, patch("app.gemini_client.time.sleep"):
            # Case A: 1x 503 then primary succeeds
            def side_effect_retry(**kwargs):
                calls.append(kwargs)
                if len(calls) == 1:
                    raise Err503("503 Unavailable")
                return SimpleNamespace(output_text='{"worker_name": "Suresh", "severity": "serious", "suspected_factors": [], "questions_hi": [], "missing_fields": []}')

            mock_genai.return_value.interactions.create.side_effect = side_effect_retry
            gc = GeminiClient(test_settings)
            out = gc.call_structured(
                model="gemini-4-hydrogen",
                system_instruction="sys",
                user_input="hi",
                response_schema=IncidentIntake,
                endpoint="intake",
                case_id="c1",
            )
            self.assertEqual(out.worker_name, "Suresh")
            self.assertEqual(len(calls), 2)
            self.assertTrue(all(c["store"] is False for c in calls))
            self.assertEqual(calls[1]["model"], "gemini-4-hydrogen")

            # Case B: 2x 503 -> switches to MODEL_FALLBACK
            calls.clear()

            def side_effect_fallback(**kwargs):
                calls.append(kwargs)
                if len(calls) <= 2:
                    raise Err503("503 Unavailable")
                return SimpleNamespace(output_text='{"worker_name": "Ramesh", "severity": "minor", "suspected_factors": [], "questions_hi": [], "missing_fields": []}')

            mock_genai.return_value.interactions.create.side_effect = side_effect_fallback
            out2 = gc.call_structured(
                model="gemini-4-hydrogen",
                system_instruction="sys",
                user_input="hi",
                response_schema=IncidentIntake,
                endpoint="intake",
                case_id="c2",
            )
            self.assertEqual(out2.worker_name, "Ramesh")
            self.assertEqual(len(calls), 3)
            self.assertEqual(calls[2]["model"], "gemini-3.8-flash")
            self.assertTrue(all(c["store"] is False for c in calls))


class StoreAndLoggingTests(unittest.TestCase):
    def test_firestore_403_falls_back_to_gcs_and_logs_once(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = get_settings()
            s = Settings(
                gemini_api_key="test",
                model_fast=base.model_fast,
                model_reason=base.model_reason,
                model_fallback=base.model_fallback,
                google_cloud_project=base.google_cloud_project,
                bucket_name=base.bucket_name,
                rules_path=base.rules_path,
                sample_policy_path=base.sample_policy_path,
                local_store_dir=Path(tmp),
            )
            cs = CaseStore(s)
            mock_fs = MagicMock()
            mock_fs.collection.return_value.document.return_value.set.side_effect = PermissionDenied("403")
            cs._firestore_client = mock_fs

            gcs_objects: dict[str, str] = {}

            class FakeBlob:
                def __init__(self, name: str) -> None:
                    self.name = name

                def upload_from_string(self, data: str, content_type: str = "") -> None:
                    gcs_objects[self.name] = data

                def exists(self) -> bool:
                    return self.name in gcs_objects

                def download_as_text(self, encoding: str = "utf-8") -> str:
                    return gcs_objects[self.name]

                def delete(self) -> None:
                    gcs_objects.pop(self.name, None)

            fake_bucket = MagicMock()
            fake_bucket.blob.side_effect = lambda name: FakeBlob(name)
            cs._gcs_client = MagicMock()
            cs._gcs_client.bucket.return_value = fake_bucket

            with patch("app.store.log_event") as mock_log:
                rec = cs.create_case("11111111-1111-4111-8111-111111111111")
                rec.pdf_uri = "gs://bucket/uploads/1/policy.pdf"
                cs.save_case(rec)
                loaded = cs.get_case(rec.case_id)
                self.assertIsNotNone(loaded)
                self.assertEqual(loaded.pdf_uri, "gs://bucket/uploads/1/policy.pdf")
                self.assertIn(f"cases/{rec.case_id}.json", gcs_objects)
                fallback_calls = [c for c in mock_log.call_args_list if c.args[0] == "store_fallback"]
                self.assertEqual(len(fallback_calls), 1)
                self.assertEqual(fallback_calls[0].kwargs["store_backend"], "gcs_json_fallback")
                cs.delete_case(rec.case_id)
                self.assertNotIn(f"cases/{rec.case_id}.json", gcs_objects)

    def test_local_tmp_store_crud(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = get_settings()
            s = Settings(
                gemini_api_key="test",
                model_fast=base.model_fast,
                model_reason=base.model_reason,
                model_fallback=base.model_fallback,
                google_cloud_project=base.google_cloud_project,
                bucket_name=base.bucket_name,
                rules_path=base.rules_path,
                sample_policy_path=base.sample_policy_path,
                local_store_dir=Path(tmp),
            )
            with patch.dict("os.environ", {"CLAIMSAATHI_LOCAL_ONLY": "1"}):
                cs = CaseStore(s)
                rec = cs.create_case("22222222-2222-4222-8222-222222222222")
                uri = cs.save_policy_pdf(rec.case_id, b"%PDF-1.4\n...")
                self.assertTrue(Path(uri).exists())
                self.assertIsNotNone(cs.get_case(rec.case_id))
                cs.delete_case(rec.case_id)
                self.assertIsNone(cs.get_case(rec.case_id))

    def test_privacy_logger_strips_pii(self) -> None:
        with patch("app.logging_utils._LOGGER.info") as mock_info:
            log_event(
                "test_event",
                case_id="abc",
                verdict="likely_covered",
                injury_description="Suresh hand crushed",
                worker_name="Suresh",
                pdf_text="Secret PDF text",
            )
            logged = json.loads(mock_info.call_args.args[0])
            self.assertEqual(logged["case_id"], "abc")
            self.assertEqual(logged["verdict"], "likely_covered")
            self.assertNotIn("injury_description", logged)
            self.assertNotIn("worker_name", logged)
            self.assertNotIn("pdf_text", logged)


class ApiEndpointTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        base = get_settings()
        self._test_settings = Settings(
            gemini_api_key="test-key",
            model_fast=base.model_fast,
            model_reason=base.model_reason,
            model_fallback=base.model_fallback,
            google_cloud_project=base.google_cloud_project,
            bucket_name=base.bucket_name,
            rules_path=base.rules_path,
            sample_policy_path=base.sample_policy_path,
            local_store_dir=Path(self._tmp.name),
        )
        self._orig_store = main_mod.store
        self._orig_limiter = main_mod.rate_limiter
        with patch.dict("os.environ", {"CLAIMSAATHI_LOCAL_ONLY": "1"}):
            main_mod.store = CaseStore(self._test_settings)
        main_mod.rate_limiter = IPRateLimiter(max_requests=5, window_seconds=60)
        self.client = TestClient(main_mod.app)

    def tearDown(self) -> None:
        main_mod.store = self._orig_store
        main_mod.rate_limiter = self._orig_limiter
        self._tmp.cleanup()

    def test_health_and_bad_inputs(self) -> None:
        self.assertEqual(self.client.get("/").status_code, 200)
        self.assertEqual(self.client.get("/health").status_code, 200)
        self.assertEqual(self.client.get("/healthz").status_code, 200)

        self.assertEqual(self.client.get("/api/cases/not-a-uuid").status_code, 400)
        self.assertEqual(
            self.client.get("/api/cases/99999999-9999-4999-8999-999999999999").status_code,
            404,
        )

        cid = self.client.post("/api/cases").json()["case_id"]
        # Check/draft before intake -> 400
        self.assertEqual(self.client.post(f"/api/cases/{cid}/check", json={}).status_code, 400)
        self.assertEqual(self.client.post(f"/api/cases/{cid}/draft").status_code, 400)

        # Non-PDF upload -> 400
        bad_pdf = self.client.post(
            f"/api/cases/{cid}/policy",
            files={"file": ("evil.txt", b"not a pdf", "application/pdf")},
        )
        self.assertEqual(bad_pdf.status_code, 400)

        # Oversized PDF -> 413
        big_pdf = self.client.post(
            f"/api/cases/{cid}/policy",
            files={"file": ("big.pdf", b"%PDF-" + b"0" * (10 * 1024 * 1024 + 5), "application/pdf")},
        )
        self.assertEqual(big_pdf.status_code, 413)

    def test_rate_limit_and_mocked_happy_path(self) -> None:
        cid = self.client.post("/api/cases").json()["case_id"]
        mock_pol = _sample_policy_obj()
        mock_intake = IncidentIntake(
            worker_name="Suresh",
            job_role="machine operator",
            accident_date="2026-12-18",
            on_premises=True,
            during_employment=True,
            severity="serious",
            expected_days_off=30,
            esi_covered=False,
            questions_hi=["उम्र क्या है?"],
            missing_fields=["worker_age"],
        )
        mock_verdict = CoverageVerdict(
            coverage="likely_covered",
            stop_wc_flow=False,
            headline_hi="संभवतः कवर है",
            reasoning_hi="ऑपरेटिव क्लॉज़ के अंतर्गत आता है।",
            reasoning_en="Covered under operative clause.",
        )
        mock_pack = ClaimPack(
            intimation_letter_en="DRAFT ONLY — REVIEW WITH YOUR INSURANCE BROKER BEFORE SENDING\nAge: [to be filled]",
            owner_summary_hi=["1", "2", "3", "4", "5"],
        )

        with (
            patch("app.main._get_gemini", return_value=MagicMock()),
            patch("app.main.read_policy_pdf", return_value=mock_pol),
            patch("app.main.process_intake", return_value=mock_intake),
            patch("app.main.run_coverage_check", return_value=mock_verdict),
            patch("app.main.generate_claim_pack", return_value=mock_pack),
        ):
            self.assertEqual(self.client.post(f"/api/cases/{cid}/policy/sample").status_code, 200)
            self.assertEqual(
                self.client.post(f"/api/cases/{cid}/intake", json={"message": "Suresh hurt"}).status_code,
                200,
            )
            self.assertEqual(self.client.post(f"/api/cases/{cid}/check", json={}).status_code, 200)
            self.assertEqual(self.client.post(f"/api/cases/{cid}/draft").status_code, 200)
            self.assertEqual(self.client.post(f"/api/cases/{cid}/draft").status_code, 200)
            self.assertEqual(self.client.get(f"/api/cases/{cid}").status_code, 200)
            # 6th Gemini-endpoint call from same IP exceeds max_requests=5 -> 429
            self.assertEqual(self.client.post(f"/api/cases/{cid}/draft").status_code, 429)

        self.assertEqual(self.client.delete(f"/api/cases/{cid}").status_code, 200)

    def test_tts_wav_wrapper_and_audio_cache_endpoint(self) -> None:
        raw_pcm = b"\x00\x01" * 100
        wrapped = ensure_wav_bytes(raw_pcm, "audio/L16;rate=24000")
        self.assertEqual(wrapped[:4], b"RIFF")
        self.assertEqual(wrapped[8:12], b"WAVE")
        self.assertEqual(ensure_wav_bytes(wrapped, "audio/wav"), wrapped)

        cid = self.client.post("/api/cases").json()["case_id"]
        # 400 before draft exists
        self.assertEqual(self.client.get(f"/api/cases/{cid}/draft/audio").status_code, 400)

        rec = main_mod.store.get_case(cid)
        rec.claim_file = ClaimPack(
            intimation_letter_en="DRAFT ONLY",
            owner_summary_hi=["1", "2", "3", "4", "5"],
        )
        main_mod.store.save_case(rec)

        with patch("app.main.synthesize_hindi_summary", return_value=wrapped) as mock_tts:
            r1 = self.client.get(f"/api/cases/{cid}/draft/audio")
            self.assertEqual(r1.status_code, 200)
            self.assertEqual(r1.headers.get("x-audio-cache"), "MISS")
            self.assertEqual(r1.content, wrapped)
            self.assertEqual(mock_tts.call_count, 1)

            r2 = self.client.get(f"/api/cases/{cid}/draft/audio")
            self.assertEqual(r2.status_code, 200)
            self.assertEqual(r2.headers.get("x-audio-cache"), "HIT")
            self.assertEqual(r2.content, wrapped)
            self.assertEqual(mock_tts.call_count, 1)

        self.assertEqual(self.client.delete(f"/api/cases/{cid}").status_code, 200)
        self.assertIsNone(main_mod.store.get_summary_audio(cid))

    def test_deadlines_ics_and_conditional_authority_report_and_ui_strings(self) -> None:
        cid = self.client.post("/api/cases").json()["case_id"]
        self.assertEqual(self.client.get(f"/api/cases/{cid}/deadlines.ics").status_code, 400)

        rec = main_mod.store.get_case(cid)
        rec.policy = _sample_policy_obj()
        rec.checks = CoverageVerdict(
            coverage="likely_covered",
            stop_wc_flow=False,
            headline_hi="ok",
            reasoning_hi="ok",
            reasoning_en="ok",
            deadlines=[
                DeadlineItem(
                    label_en="Report serious injury to Competent Authority",
                    label_hi="सक्षम अधिकारी को सूचना",
                    due_date="2026-12-25",
                    days_remaining=7,
                    urgent=True,
                    source="Code on Social Security, 2020, s.73",
                )
            ],
        )
        main_mod.store.save_case(rec)

        ics_resp = self.client.get(f"/api/cases/{cid}/deadlines.ics")
        self.assertEqual(ics_resp.status_code, 200)
        self.assertIn("text/calendar", ics_resp.headers.get("content-type", ""))
        self.assertIn("BEGIN:VCALENDAR", ics_resp.text)
        self.assertIn("DTSTART;VALUE=DATE:20261225", ics_resp.text)
        self.assertIn("TRIGGER:-P1D", ics_resp.text)
        self.assertIn("TRIGGER:PT0S", ics_resp.text)
        self.assertNotIn("Suresh", ics_resp.text)

        mock_gem = MagicMock()
        mock_gem.call_structured.side_effect = [
            ClaimPackLLM(
                intimation_letter_en="DRAFT ONLY — REVIEW WITH YOUR INSURANCE BROKER BEFORE SENDING\n\nBody",
                owner_summary_hi=["1", "2", "3", "4", "5"],
            ),
            AuthorityReportLLM(
                report_letter_en="To,\nThe Competent Authority\n\nBody",
                hindi_note_3lines=["नोट 1", "नोट 2", "नोट 3"],
            ),
        ]
        intake = IncidentIntake(job_role="machine operator", severity="serious", expected_days_off=30)
        verdict_with_auth = CoverageVerdict(
            coverage="likely_covered",
            stop_wc_flow=False,
            headline_hi="ok",
            reasoning_hi="ok",
            reasoning_en="ok",
            flags=[
                RuleFlag(
                    code="AUTHORITY_NOTICE_7D",
                    severity="urgent",
                    message_hi="7 दिन में सूचना",
                    message_en="7 day notice",
                    source="Code on Social Security, 2020, s.73",
                )
            ],
        )
        pack_with_auth = generate_claim_pack(
            policy=_sample_policy_obj(),
            intake=intake,
            checks=verdict_with_auth,
            case_id=cid,
            gemini=mock_gem,
        )
        self.assertIsNotNone(pack_with_auth.authority_report)
        self.assertIn("Format may differ by state; confirm with your broker.", pack_with_auth.authority_report.report_letter_en)
        self.assertIn("DRAFT", pack_with_auth.authority_report.report_letter_en)
        self.assertEqual(len(pack_with_auth.authority_report.hindi_note_3lines), 3)

        mock_gem.call_structured.side_effect = [
            ClaimPackLLM(
                intimation_letter_en="DRAFT ONLY — REVIEW WITH YOUR INSURANCE BROKER BEFORE SENDING\n\nBody",
                owner_summary_hi=["1", "2", "3", "4", "5"],
            )
        ]
        verdict_no_auth = CoverageVerdict(
            coverage="likely_covered",
            stop_wc_flow=False,
            headline_hi="ok",
            reasoning_hi="ok",
            reasoning_en="ok",
            flags=[],
        )
        pack_no_auth = generate_claim_pack(
            policy=_sample_policy_obj(),
            intake=intake,
            checks=verdict_no_auth,
            case_id=cid,
            gemini=mock_gem,
        )
        self.assertIsNone(pack_no_auth.authority_report)

        js_text = (Path(__file__).resolve().parent.parent / "app" / "static" / "app.js").read_text(encoding="utf-8")
        self.assertIn("📅 रिमाइंडर जोड़ें", js_text)
        self.assertIn("deadlines.ics", js_text)
        self.assertIn("📲 ब्रोकर को भेजें", js_text)
        self.assertIn("https://wa.me/?text=", js_text)
        self.assertIn("authority_report", js_text)
        self.assertEqual(self.client.delete(f"/api/cases/{cid}").status_code, 200)

    def test_doc_photo_masking_consistency_and_endpoint(self) -> None:
        # 1. ID scrubbing
        raw_id = ExtractedDocPhoto(
            doc_type="worker_id_card",
            worker_name="Suresh ID 9876 5432 1098",
            id_last4="987654321098",
        )
        scrubbed = scrub_id_numbers(raw_id)
        self.assertEqual(scrubbed.id_last4, "XXXX-1098")
        self.assertNotIn("9876", scrubbed.worker_name or "")
        self.assertIn("XXXX-1098", scrubbed.worker_name or "")

        pan_id = ExtractedDocPhoto(
            doc_type="worker_id_card",
            worker_name="PAN ABCDE1234F",
            id_last4="ABCDE1234F",
        )
        scrubbed_pan = scrub_id_numbers(pan_id)
        self.assertEqual(scrubbed_pan.id_last4, "XXXX-234F")
        self.assertNotIn("ABCDE", scrubbed_pan.worker_name or "")

        # 2. Magic byte detection
        self.assertEqual(detect_image_mime(b"\x89PNG\r\n\x1a\n" + b"\x00" * 10), "image/png")
        self.assertEqual(detect_image_mime(b"\xff\xd8\xff\xe0" + b"\x00" * 10), "image/jpeg")
        self.assertIsNone(detect_image_mime(b"%PDF-1.4\n..."))

        # 3. Consistency mismatches (date, body part, hospital)
        intake = IncidentIntake(
            worker_name="Suresh",
            accident_date="2026-12-18",
            injury_description_en="Right hand crushed in press machine",
            hospital_name="City Hospital",
            severity="serious",
        )
        mismatched = ExtractedDocPhoto(
            doc_type="hospital_slip",
            hospital_name="Apollo Hospital",
            document_date="2026-12-15",
            injured_body_part="left leg fracture",
        )
        warnings = check_doc_consistency(intake, [mismatched])
        fields = {w.field for w in warnings}
        self.assertEqual(fields, {"date", "body_part", "hospital"})
        self.assertTrue(
            all("बीमा कंपनियां अलग-अलग जानकारी पर क्लेम रोकती हैं — भेजने से पहले ठीक करें" == w.message_hi for w in warnings)
        )

        # 4. Checklist tick + gap filling + endpoint (zero GCS upload!)
        cid = self.client.post("/api/cases").json()["case_id"]
        rec = main_mod.store.get_case(cid)
        rec.intake = intake
        rec.claim_file = ClaimPack(
            intimation_letter_en="DRAFT ONLY\n\nWorker Name: [to be filled]\nHospital: [to be filled]\nContact Phone: [to be filled]",
            owner_summary_hi=["1", "2", "3", "4", "5"],
            document_checklist=[
                DocumentItem(doc_en="Hospital / doctor treatment records", doc_hi="अस्पताल कागज़"),
                DocumentItem(doc_en="Worker identity proof (Aadhaar)", doc_hi="पहचान पत्र"),
            ],
        )
        main_mod.store.save_case(rec)

        png_bytes = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
        self.assertEqual(
            self.client.post(
                f"/api/cases/{cid}/documents/photo",
                files={"file": ("bad.txt", b"not an image", "text/plain")},
            ).status_code,
            400,
        )
        self.assertEqual(
            self.client.post(
                f"/api/cases/{cid}/documents/photo",
                files={"file": ("huge.png", b"\x89PNG\r\n\x1a\n" + b"\x00" * (8 * 1024 * 1024 + 5), "image/png")},
            ).status_code,
            413,
        )

        with (
            patch("app.main._get_gemini", return_value=MagicMock()),
            patch("app.main.analyze_document_photo", return_value=mismatched),
            patch.object(main_mod.store, "save_policy_pdf") as mock_gcs_upload,
        ):
            resp = self.client.post(
                f"/api/cases/{cid}/documents/photo",
                files={"file": ("slip.png", png_bytes, "image/png")},
            )
            self.assertEqual(resp.status_code, 200)
            mock_gcs_upload.assert_not_called()
            body = resp.json()
            self.assertTrue(body["claim_file"]["document_checklist"][0]["checked"])
            self.assertFalse(body["claim_file"]["document_checklist"][1]["checked"])
            self.assertIn("Apollo Hospital", body["claim_file"]["intimation_letter_en"])
            self.assertIn("Contact Phone: [to be filled]", body["claim_file"]["intimation_letter_en"])
            self.assertEqual(len(body["consistency_warnings"]), 3)

        self.assertEqual(self.client.delete(f"/api/cases/{cid}").status_code, 200)

    def test_witness_statement_template_prefill_and_gaps(self) -> None:
        from app.schemas import ClaimPackLLM, CoverageVerdict, IncidentIntake, PolicyExtraction

        policy = PolicyExtraction(
            insurer_name="Sample General Insurance",
            policy_number="WC-2026-999",
            insured_name="Bharat Precision Works Pvt. Ltd.",
            insured_address="Plot 42, Okhla Industrial Area, Phase II, New Delhi",
            period_from="2026-01-01",
            period_to="2026-12-31",
            employees_covered=25,
            claim_notice_days=7,
        )
        intake_on_site = IncidentIntake(
            worker_name="Ramesh Kumar",
            job_role="Machine Operator",
            accident_date="2026-12-18",
            accident_time="10:30 AM",
            on_premises=True,
            during_employment=True,
            severity="serious",
            hospital_name=None,
        )
        txt_on_site = build_witness_statement_hi(policy, intake_on_site)
        self.assertIn("DRAFT", txt_on_site)
        self.assertIn("गवाह का बयान", txt_on_site)
        self.assertIn("WC-2026-999", txt_on_site)
        self.assertIn("Ramesh Kumar (Machine Operator)", txt_on_site)
        self.assertIn("18-12-2026", txt_on_site)
        self.assertIn("10:30 AM", txt_on_site)
        self.assertIn("Plot 42, Okhla Industrial Area, Phase II, New Delhi", txt_on_site)
        self.assertIn("1. गवाह का पूरा नाम: [to be filled]", txt_on_site)
        self.assertIn("3. घायल कर्मचारी से संबंध", txt_on_site)
        self.assertIn("गवाह के हस्ताक्षर", txt_on_site)

        # Off-site accident leaves place as [to be filled] instead of factory address
        intake_off_site = intake_on_site.model_copy(update={"on_premises": False, "accident_time": None})
        txt_off_site = build_witness_statement_hi(policy, intake_off_site)
        self.assertIn("6. घटना का स्थान (Place): [to be filled]", txt_off_site)
        self.assertIn("समय: [to be filled]", txt_off_site)

        # generate_claim_pack includes witness_statement_hi without needing extra Gemini calls
        fake_gemini = MagicMock()
        fake_gemini.call_structured.return_value = ClaimPackLLM(
            intimation_letter_en="DRAFT ONLY\n\nDear Sir/Madam,\nTest.",
            owner_summary_hi=["1", "2", "3", "4", "5"],
        )
        pack = generate_claim_pack(
            case_id="case-witness",
            policy=policy,
            intake=intake_on_site,
            checks=CoverageVerdict(
                coverage="likely_covered",
                headline_hi="कवर होने की संभावना",
                reasoning_hi="कारण",
                reasoning_en="Reason",
            ),
            gemini=fake_gemini,
            settings=get_settings(),
        )
        self.assertIsNotNone(pack.witness_statement_hi)
        self.assertIn("गवाह का बयान", pack.witness_statement_hi or "")

        # Verify photo hospital extraction fills hospital gap in witness_statement_hi
        from app.schemas import ExtractedDocPhoto

        filled = fill_letter_gaps(
            txt_on_site,
            ExtractedDocPhoto(doc_type="hospital_slip", hospital_name="AIIMS Trauma Centre"),
            intake_on_site,
        )
        self.assertIn("AIIMS Trauma Centre", filled)

        # Verify static UI exposes witness statement copy and print buttons
        js_text = Path("app/static/app.js").read_text(encoding="utf-8")
        self.assertIn("witness-statement-card", js_text)
        self.assertIn("गवाह बयान कॉपी करें", js_text)
        self.assertIn("गवाह बयान प्रिंट करें", js_text)

    def test_security_headers_favicon_robots_and_manifest(self) -> None:
        r_index = self.client.get("/")
        self.assertEqual(r_index.status_code, 200)
        self.assertEqual(r_index.headers.get("x-content-type-options"), "nosniff")
        self.assertEqual(r_index.headers.get("x-frame-options"), "DENY")
        self.assertEqual(r_index.headers.get("referrer-policy"), "strict-origin-when-cross-origin")
        self.assertIn("default-src 'self'", r_index.headers.get("content-security-policy", ""))
        self.assertIn("max-age=31536000", r_index.headers.get("strict-transport-security", ""))

        r_fav = self.client.get("/favicon.ico")
        self.assertEqual(r_fav.status_code, 200)
        self.assertIn("svg", r_fav.headers.get("content-type", ""))
        self.assertIn("max-age=2592000", r_fav.headers.get("cache-control", ""))

        r_robots = self.client.get("/robots.txt")
        self.assertEqual(r_robots.status_code, 200)
        self.assertIn("Allow: /", r_robots.text)

        r_css = self.client.get("/static/styles.css")
        self.assertEqual(r_css.status_code, 200)
        self.assertIn("max-age=2592000", r_css.headers.get("cache-control", ""))

        r_manifest = self.client.get("/static/manifest.webmanifest")
        self.assertEqual(r_manifest.status_code, 200)
        manifest = json.loads(r_manifest.text)
        self.assertEqual(manifest["name"].startswith("ClaimSaathi"), True)
        self.assertEqual(manifest["display"], "standalone")

        r_case = self.client.post("/api/cases")
        self.assertEqual(r_case.status_code, 200)
        self.assertEqual(r_case.headers.get("cache-control"), "no-store")
        cid = r_case.json()["case_id"]
        self.assertEqual(self.client.delete(f"/api/cases/{cid}").status_code, 200)

    def test_i18n_a11y_and_sdlc_ui_controls(self) -> None:
        html = Path("app/static/index.html").read_text(encoding="utf-8")
        js = Path("app/static/app.js").read_text(encoding="utf-8")
        for token in (
            "lang-en",
            "lang-hi",
            "btn-a11y-toggle",
            "btn-read-page",
            "btn-contrast-toggle",
            "confirm-delete-modal",
            "shortcuts-modal",
            "offline-banner",
            'src="/static/app.js" defer',
            "application/ld+json",
            "manifest.webmanifest",
        ):
            self.assertIn(token, html)
        for token in ("btn-download-pack", "readiness-box", "PREVIEW_SCENARIOS", "DEMO_CASES"):
            self.assertIn(token, js)

    def test_roadmap_statutory_guards_s85_s81_s73_and_period(self) -> None:
        # s.73 fracture trigger even without expected_days_off
        r_frac = compute_deadlines(
            accident_date="2026-12-18",
            severity="serious",
            expected_days_off=None,
            on_premises=True,
            claim_notice_days=7,
            claim_notice_page=4,
            reference_date="2026-12-18",
            injury_description="Left forearm fracture after fall",
        )
        self.assertTrue(r_frac["serious_injury_rule_triggered"])
        self.assertTrue(any(f["code"] == "AUTHORITY_NOTICE_7D" for f in r_frac["flags"]))

        # s.81 fatal direct cash settlement prohibition
        r_death = compute_deadlines(
            accident_date="2026-12-18",
            severity="death",
            on_premises=True,
            reference_date="2026-12-18",
        )
        self.assertTrue(
            any(f["code"] == "FATAL_DEPOSIT_REQUIRED" and "s.81" in f["source"] for f in r_death["flags"])
        )

        # s.85 contract worker missing extension + policy period outside + medical extension absent
        pol_basic = _sample_policy_obj().model_copy(update={"extensions": []})
        intake_contract = IncidentIntake(
            accident_date="2028-01-10",  # outside 2026-04-01..2027-03-31
            is_contract_worker=True,
            severity="serious",
        )
        guard_codes = {f["code"] for f in check_policy_coverage_guards(pol_basic, intake_contract)}
        self.assertIn("CONTRACT_LABOUR_EXTENSION_MISSING", guard_codes)
        self.assertIn("POLICY_PERIOD_OUTSIDE", guard_codes)
        self.assertIn("MEDICAL_EXTENSION_ABSENT", guard_codes)

        # When contractor + medical extensions exist and accident is within period
        pol_ext = _sample_policy_obj().model_copy(
            update={"extensions": ["Medical Expenses Extension", "Contract Labour Extension"]}
        )
        intake_ok = IncidentIntake(accident_date="2026-12-18", is_contract_worker=True, severity="serious")
        guard_codes_ok = {f["code"] for f in check_policy_coverage_guards(pol_ext, intake_ok)}
        self.assertNotIn("CONTRACT_LABOUR_EXTENSION_MISSING", guard_codes_ok)
        self.assertNotIn("POLICY_PERIOD_OUTSIDE", guard_codes_ok)
        self.assertIn("MEDICAL_EXTENSION_PRESENT", guard_codes_ok)

    def test_policy_health_audit_and_accident_register(self) -> None:
        # Healthy policy (active, both extensions, verified quotes, normal wage)
        pol = _sample_policy_obj().model_copy(
            update={
                "extensions": ["Medical Expenses Extension", "Contractor Extension"],
                "employee_categories": [
                    EmployeeCategory(category="Machine operators", count=10, annual_wages_amount=3000000.0)
                ],
            }
        )
        rep_ok = audit_policy_health(pol, reference_date="2026-12-19")
        self.assertEqual(rep_ok.overall_status, "healthy")
        self.assertEqual(rep_ok.score, 5)

        # Expired + unverified + missing extensions + low wage
        pol_bad = _sample_policy_obj(unverified_count=2).model_copy(
            update={
                "period_to": "2026-06-01",
                "extensions": [],
                "employee_categories": [
                    EmployeeCategory(category="Helpers", count=10, annual_wages_amount=600000.0)
                ],
            }
        )
        rep_bad = audit_policy_health(pol_bad, reference_date="2026-12-19")
        self.assertEqual(rep_bad.overall_status, "action_needed")
        bad_codes = {i.code for i in rep_bad.items}
        self.assertIn("POLICY_EXPIRED", bad_codes)
        self.assertIn("LOW_DECLARED_WAGE", bad_codes)
        self.assertIn("QUOTES_UNVERIFIED", bad_codes)

        # API endpoint check
        cid = self.client.post("/api/cases").json()["case_id"]
        self.assertEqual(self.client.get(f"/api/cases/{cid}/policy/health").status_code, 400)
        rec = main_mod.store.get_case(cid)
        rec.policy = pol
        main_mod.store.save_case(rec)
        r_health = self.client.get(f"/api/cases/{cid}/policy/health?reference_date=2026-12-19")
        self.assertEqual(r_health.status_code, 200)
        self.assertEqual(r_health.json()["overall_status"], "healthy")

        # Deterministic Factory Accident Register Entry
        reg = build_accident_register_hi(
            pol,
            IncidentIntake(
                worker_name="Suresh",
                worker_age=32,
                job_role="Machine operator",
                is_contract_worker=True,
                accident_date="2026-12-18",
                on_premises=True,
                severity="serious",
            ),
        )
        self.assertIn("DRAFT", reg)
        self.assertIn("Factory Accident Register", reg)
        self.assertIn("s.85", reg)
        self.assertIn("18-12-2026", reg)
        self.assertEqual(self.client.delete(f"/api/cases/{cid}").status_code, 200)

    def test_audio_intake_endpoint_in_memory_only(self) -> None:
        self.assertEqual(detect_audio_mime(b"\x1a\x45\xdf\xa3" + b"\x00" * 16), "audio/webm")
        self.assertEqual(detect_audio_mime(b"OggS" + b"\x00" * 16), "audio/ogg")
        self.assertEqual(detect_audio_mime(b"RIFF\x00\x00\x00\x00WAVE" + b"\x00" * 8), "audio/wav")
        self.assertIsNone(detect_audio_mime(b"not-audio-bytes-here"))

        cid = self.client.post("/api/cases").json()["case_id"]
        # Invalid magic bytes -> 400
        bad = self.client.post(
            f"/api/cases/{cid}/intake/audio",
            files={"file": ("evil.bin", b"not-audio-bytes-here", "audio/webm")},
        )
        self.assertEqual(bad.status_code, 400)
        # Oversized audio -> 413
        big = self.client.post(
            f"/api/cases/{cid}/intake/audio",
            files={"file": ("big.webm", b"\x1a\x45\xdf\xa3" + b"\x00" * (8 * 1024 * 1024 + 5), "audio/webm")},
        )
        self.assertEqual(big.status_code, 413)

        mocked_intake = IncidentIntake(
            worker_name="Ramesh",
            severity="serious",
            transcript_text="रमेश का दाहिना हाथ मशीन में आ गया।",
            questions_hi=["उम्र क्या है?"],
        )
        with (
            patch("app.main._get_gemini", return_value=MagicMock()),
            patch("app.main.process_audio_intake", return_value=mocked_intake),
            patch.object(main_mod.store, "save_policy_pdf") as mock_gcs_upload,
        ):
            ok = self.client.post(
                f"/api/cases/{cid}/intake/audio",
                files={"file": ("clip.webm", b"\x1a\x45\xdf\xa3" + b"\x01" * 40, "audio/webm")},
            )
            self.assertEqual(ok.status_code, 200)
            mock_gcs_upload.assert_not_called()
            self.assertEqual(ok.json()["intake"]["worker_name"], "Ramesh")
            self.assertEqual(ok.json()["intake"]["transcript_text"], "रमेश का दाहिना हाथ मशीन में आ गया।")
        self.assertEqual(self.client.delete(f"/api/cases/{cid}").status_code, 200)

    def test_pdf_dossier_export_and_broker_share_pin_flow(self) -> None:
        import io
        from pypdf import PdfReader

        cid = self.client.post("/api/cases").json()["case_id"]
        self.assertEqual(self.client.get(f"/api/cases/{cid}/draft.pdf").status_code, 400)

        rec = main_mod.store.get_case(cid)
        rec.policy = _sample_policy_obj()
        rec.intake = IncidentIntake(
            worker_name="Suresh",
            job_role="Machine operator",
            accident_date="2026-12-18",
            on_premises=True,
            severity="serious",
            expected_days_off=30,
        )
        rec.checks = CoverageVerdict(
            coverage="likely_covered",
            stop_wc_flow=False,
            headline_hi="संभवतः कवर है",
            reasoning_hi="कवर",
            reasoning_en="Covered under operative clause.",
            deadlines=[
                DeadlineItem(
                    label_en="Written notice to insurer",
                    label_hi="बीमा कंपनी सूचना",
                    due_date="2026-12-25",
                    days_remaining=6,
                    urgent=True,
                    source="Policy p.4",
                )
            ],
        )
        rec.claim_file = ClaimPack(
            intimation_letter_en="DRAFT ONLY — REVIEW WITH BROKER\n\nDear Sir/Madam,\nTest letter body.",
            owner_summary_hi=["1", "2", "3", "4", "5"],
            document_checklist=[DocumentItem(doc_en="Policy Schedule", doc_hi="पॉलिसी", checked=True)],
            accident_register_hi=build_accident_register_hi(rec.policy, rec.intake),
        )
        main_mod.store.save_case(rec)

        pdf_resp = self.client.get(f"/api/cases/{cid}/draft.pdf")
        self.assertEqual(pdf_resp.status_code, 200)
        self.assertEqual(pdf_resp.headers.get("content-type"), "application/pdf")
        reader = PdfReader(io.BytesIO(pdf_resp.content))
        self.assertGreaterEqual(len(reader.pages), 3)
        for page in reader.pages:
            self.assertIn("DRAFT ONLY", page.extract_text() or "")

        # Broker Share PIN flow
        share_resp = self.client.post(f"/api/cases/{cid}/share")
        self.assertEqual(share_resp.status_code, 200)
        share_data = share_resp.json()
        token = share_data["share_token"]
        pin = share_data["pin"]

        # Wrong PIN -> 403
        wrong_pin = "0000" if pin != "0000" else "9999"
        self.assertEqual(self.client.get(f"/api/share/{token}?pin={wrong_pin}").status_code, 403)
        # Valid PIN -> 200 read-only snapshot
        ok_share = self.client.get(f"/api/share/{token}?pin={pin}")
        self.assertEqual(ok_share.status_code, 200)
        self.assertTrue(ok_share.json()["read_only"])
        self.assertEqual(ok_share.json()["policy"]["policy_number"], "WC/2026/DEMO/00417")

        # Deleting the case revokes the share link
        self.assertEqual(self.client.delete(f"/api/cases/{cid}").status_code, 200)
        self.assertEqual(self.client.get(f"/api/share/{token}?pin={pin}").status_code, 404)

    def test_service_worker_minifier_and_7_languages(self) -> None:
        r_sw = self.client.get("/sw.js")
        self.assertEqual(r_sw.status_code, 200)
        self.assertIn("javascript", r_sw.headers.get("content-type", ""))
        self.assertIn("no-cache", r_sw.headers.get("cache-control", ""))
        self.assertIn("/api/", r_sw.text)

        css_raw = Path("app/static/styles.css").read_text(encoding="utf-8")
        js_raw = Path("app/static/app.js").read_text(encoding="utf-8")
        self.assertLess(len(minify_css(css_raw)), len(css_raw))
        self.assertLess(len(minify_js(js_raw)), len(js_raw))

        html = Path("app/static/index.html").read_text(encoding="utf-8")
        for tok in ('id="lang-more"', 'value="gu"', 'value="mr"', 'value="ta"', 'value="pa"', 'value="bn"', "broker-share-view", "broker-share-modal", "policy-health-card", "btn-record-audio"):
            self.assertIn(tok, html)
        for tok in ("btn-download-pdf", "btn-share-broker", "tab-register", "SPEECH_LOCALE"):
            self.assertIn(tok, js_raw)

    def test_dedicated_mobile_app_view_preserves_desktop(self) -> None:
        html = Path("app/static/index.html").read_text(encoding="utf-8")
        css = Path("app/static/styles.css").read_text(encoding="utf-8")
        js = Path("app/static/app.js").read_text(encoding="utf-8")
        for tok in (
            "mobile-bottom-nav",
            "mobile-dossier-sheet",
            "mobile-quick-grid",
            "btn-mobile-about-toggle",
            "btn-mobile-dossier",
            "mobile-about-wrap",
        ):
            self.assertIn(tok, html)
        self.assertIn("@media (max-width: 767px)", css)
        self.assertIn(".mobile-about-wrap {\n  display: contents;\n}", css)
        self.assertIn("updateMobileNav", js)
        self.assertIn("tryJumpMobileStep", js)


if __name__ == "__main__":
    unittest.main()
