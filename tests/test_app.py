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
from app.checker import _verify_cited_clauses
from app.config import Settings, get_settings
from app.gemini_client import GeminiCallError, GeminiClient
from app.logging_utils import log_event
from app.pdf_verifier import verify_policy_quotes, verify_quote
from app.rate_limit import IPRateLimiter
from app.rules_engine import check_esi_route, compute_deadlines, list_missing_docs
from app.schemas import (
    CitedClause,
    ClaimPack,
    CoverageVerdict,
    EmployeeCategory,
    IncidentIntake,
    PolicyExtraction,
    QuotedClause,
)
from app.store import CaseStore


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


if __name__ == "__main__":
    unittest.main()
