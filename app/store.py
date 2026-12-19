"""Unified CaseStore: Firestore primary -> GCS JSON fallback on 403 -> local tmp fallback offline."""

from __future__ import annotations

import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from google.api_core.exceptions import Forbidden, PermissionDenied
from google.auth.exceptions import DefaultCredentialsError

from app.config import Settings, get_settings
from app.logging_utils import log_event
from app.schemas import CaseRecord


class CaseStore:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self._firestore_client: Any = None
        self._gcs_client: Any = None
        self._firestore_disabled = False
        self._gcs_disabled = False
        self._logged_fallback: set[str] = set()

        if os.environ.get("CLAIMSAATHI_LOCAL_ONLY") == "1":
            self._firestore_disabled = True
            self._gcs_disabled = True

    def _log_backend_once(self, backend: str, reason: str) -> None:
        if backend not in self._logged_fallback:
            self._logged_fallback.add(backend)
            log_event("store_fallback", store_backend=backend, reason=reason)

    def _get_firestore(self) -> Any | None:
        if self._firestore_disabled:
            return None
        if self._firestore_client is None:
            try:
                from google.cloud import firestore

                self._firestore_client = firestore.Client(project=self.settings.google_cloud_project)
            except (DefaultCredentialsError, Exception) as exc:
                self._firestore_disabled = True
                self._log_backend_once("no_firestore", type(exc).__name__)
                return None
        return self._firestore_client

    def _get_bucket(self) -> Any | None:
        if self._gcs_disabled:
            return None
        if self._gcs_client is None:
            try:
                from google.cloud import storage

                self._gcs_client = storage.Client(project=self.settings.google_cloud_project)
            except (DefaultCredentialsError, Exception) as exc:
                self._gcs_disabled = True
                self._log_backend_once("local_tmp_fallback", type(exc).__name__)
                return None
        return self._gcs_client.bucket(self.settings.bucket_name)

    def _local_case_path(self, case_id: str) -> Path:
        self.settings.local_store_dir.mkdir(parents=True, exist_ok=True)
        return self.settings.local_store_dir / f"{case_id}.json"

    def _local_pdf_path(self, case_id: str) -> Path:
        self.settings.local_store_dir.mkdir(parents=True, exist_ok=True)
        return self.settings.local_store_dir / f"{case_id}_policy.pdf"

    def _local_audio_path(self, case_id: str) -> Path:
        self.settings.local_store_dir.mkdir(parents=True, exist_ok=True)
        return self.settings.local_store_dir / f"{case_id}_summary.wav"

    def _local_share_path(self, token: str) -> Path:
        self.settings.local_store_dir.mkdir(parents=True, exist_ok=True)
        return self.settings.local_store_dir / f"share_{token}.json"

    def create_case(self, case_id: str) -> CaseRecord:
        now = datetime.now(timezone.utc).isoformat()
        record = CaseRecord(case_id=case_id, created_at=now, updated_at=now)
        self.save_case(record)
        return record

    def save_case(self, record: CaseRecord) -> None:
        now_dt = datetime.now(timezone.utc)
        record.updated_at = now_dt.isoformat()
        payload = record.model_dump()

        fs = self._get_firestore()
        if fs is not None:
            try:
                fs_payload = dict(payload)
                fs_payload["expire_at"] = now_dt + timedelta(hours=self.settings.ttl_hours)
                fs.collection("cases").document(record.case_id).set(fs_payload)
                return
            except (PermissionDenied, Forbidden) as exc:
                self._firestore_disabled = True
                self._log_backend_once("gcs_json_fallback", type(exc).__name__)
            except DefaultCredentialsError as exc:
                self._firestore_disabled = True
                self._log_backend_once("no_firestore_creds", type(exc).__name__)

        bucket = self._get_bucket()
        if bucket is not None:
            try:
                blob = bucket.blob(f"cases/{record.case_id}.json")
                blob.upload_from_string(
                    record.model_dump_json(),
                    content_type="application/json",
                )
                self._log_backend_once("gcs_json_fallback", "firestore_unavailable")
                return
            except (PermissionDenied, Forbidden, DefaultCredentialsError, Exception) as exc:
                self._gcs_disabled = True
                self._log_backend_once("local_tmp_fallback", type(exc).__name__)

        self._log_backend_once("local_tmp_fallback", "offline_or_local")
        self._local_case_path(record.case_id).write_text(
            record.model_dump_json(), encoding="utf-8"
        )

    def get_case(self, case_id: str) -> CaseRecord | None:
        fs = self._get_firestore()
        if fs is not None:
            try:
                snap = fs.collection("cases").document(case_id).get()
                if snap.exists:
                    data = snap.to_dict() or {}
                    data.pop("expire_at", None)
                    return CaseRecord.model_validate(data)
            except (PermissionDenied, Forbidden) as exc:
                self._firestore_disabled = True
                self._log_backend_once("gcs_json_fallback", type(exc).__name__)
            except DefaultCredentialsError as exc:
                self._firestore_disabled = True
                self._log_backend_once("no_firestore_creds", type(exc).__name__)

        bucket = self._get_bucket()
        if bucket is not None:
            try:
                blob = bucket.blob(f"cases/{case_id}.json")
                if blob.exists():
                    return CaseRecord.model_validate_json(blob.download_as_text(encoding="utf-8"))
            except (PermissionDenied, Forbidden, DefaultCredentialsError, Exception) as exc:
                self._gcs_disabled = True
                self._log_backend_once("local_tmp_fallback", type(exc).__name__)

        local_path = self._local_case_path(case_id)
        if local_path.exists():
            return CaseRecord.model_validate_json(local_path.read_text(encoding="utf-8"))
        return None

    def save_policy_pdf(self, case_id: str, pdf_bytes: bytes) -> str:
        bucket = self._get_bucket()
        if bucket is not None:
            try:
                object_name = f"uploads/{case_id}/policy.pdf"
                blob = bucket.blob(object_name)
                blob.upload_from_string(pdf_bytes, content_type="application/pdf")
                return f"gs://{self.settings.bucket_name}/{object_name}"
            except (PermissionDenied, Forbidden, DefaultCredentialsError, Exception) as exc:
                self._gcs_disabled = True
                self._log_backend_once("local_tmp_fallback", type(exc).__name__)

        local_pdf = self._local_pdf_path(case_id)
        local_pdf.write_bytes(pdf_bytes)
        return str(local_pdf)

    def get_summary_audio(self, case_id: str) -> bytes | None:
        bucket = self._get_bucket()
        if bucket is not None:
            try:
                blob = bucket.blob(f"cases/{case_id}_summary.wav")
                if blob.exists():
                    return blob.download_as_bytes()
            except (PermissionDenied, Forbidden, DefaultCredentialsError, Exception) as exc:
                self._gcs_disabled = True
                self._log_backend_once("local_tmp_fallback", type(exc).__name__)

        local_audio = self._local_audio_path(case_id)
        if local_audio.exists():
            return local_audio.read_bytes()
        return None

    def save_summary_audio(self, case_id: str, wav_bytes: bytes) -> None:
        bucket = self._get_bucket()
        if bucket is not None:
            try:
                blob = bucket.blob(f"cases/{case_id}_summary.wav")
                blob.upload_from_string(wav_bytes, content_type="audio/wav")
                return
            except (PermissionDenied, Forbidden, DefaultCredentialsError, Exception) as exc:
                self._gcs_disabled = True
                self._log_backend_once("local_tmp_fallback", type(exc).__name__)

        self._local_audio_path(case_id).write_bytes(wav_bytes)

    def delete_summary_audio(self, case_id: str) -> None:
        bucket = self._get_bucket()
        if bucket is not None:
            try:
                blob = bucket.blob(f"cases/{case_id}_summary.wav")
                if blob.exists():
                    blob.delete()
            except Exception:
                pass
        local_audio = self._local_audio_path(case_id)
        try:
            if local_audio.exists():
                local_audio.unlink()
        except Exception:
            pass

    def save_share(self, token: str, payload: dict[str, Any], ttl_hours: int = 24) -> None:
        now_dt = datetime.now(timezone.utc)
        fs = self._get_firestore()
        if fs is not None:
            try:
                fs_payload = dict(payload)
                fs_payload["expire_at"] = now_dt + timedelta(hours=ttl_hours)
                fs.collection("shares").document(token).set(fs_payload)
                return
            except (PermissionDenied, Forbidden) as exc:
                self._firestore_disabled = True
                self._log_backend_once("gcs_json_fallback", type(exc).__name__)
            except DefaultCredentialsError as exc:
                self._firestore_disabled = True
                self._log_backend_once("no_firestore_creds", type(exc).__name__)

        bucket = self._get_bucket()
        if bucket is not None:
            try:
                blob = bucket.blob(f"shares/{token}.json")
                blob.upload_from_string(
                    json.dumps(payload),
                    content_type="application/json",
                )
                return
            except (PermissionDenied, Forbidden, DefaultCredentialsError, Exception) as exc:
                self._gcs_disabled = True
                self._log_backend_once("local_tmp_fallback", type(exc).__name__)

        self._local_share_path(token).write_text(json.dumps(payload), encoding="utf-8")

    def get_share(self, token: str) -> dict[str, Any] | None:
        data: dict[str, Any] | None = None
        fs = self._get_firestore()
        if fs is not None:
            try:
                snap = fs.collection("shares").document(token).get()
                if snap.exists:
                    raw = snap.to_dict() or {}
                    raw.pop("expire_at", None)
                    data = raw
            except (PermissionDenied, Forbidden) as exc:
                self._firestore_disabled = True
                self._log_backend_once("gcs_json_fallback", type(exc).__name__)
            except DefaultCredentialsError as exc:
                self._firestore_disabled = True
                self._log_backend_once("no_firestore_creds", type(exc).__name__)

        if data is None:
            bucket = self._get_bucket()
            if bucket is not None:
                try:
                    blob = bucket.blob(f"shares/{token}.json")
                    if blob.exists():
                        data = json.loads(blob.download_as_text(encoding="utf-8"))
                except (PermissionDenied, Forbidden, DefaultCredentialsError, Exception) as exc:
                    self._gcs_disabled = True
                    self._log_backend_once("local_tmp_fallback", type(exc).__name__)

        if data is None:
            local_path = self._local_share_path(token)
            if local_path.exists():
                data = json.loads(local_path.read_text(encoding="utf-8"))

        if not data:
            return None

        expires_at = data.get("expires_at")
        if expires_at:
            try:
                exp_dt = datetime.fromisoformat(str(expires_at).replace("Z", "+00:00"))
                if datetime.now(timezone.utc) > exp_dt:
                    self.delete_share(token)
                    return None
            except ValueError:
                return None
        return data

    def delete_share(self, token: str) -> None:
        fs = self._get_firestore()
        if fs is not None:
            try:
                fs.collection("shares").document(token).delete()
            except Exception:
                pass
        bucket = self._get_bucket()
        if bucket is not None:
            try:
                blob = bucket.blob(f"shares/{token}.json")
                if blob.exists():
                    blob.delete()
            except Exception:
                pass
        local_path = self._local_share_path(token)
        try:
            if local_path.exists():
                local_path.unlink()
        except Exception:
            pass

    def delete_case(self, case_id: str) -> None:
        existing = self.get_case(case_id)
        if existing and existing.share_token:
            self.delete_share(existing.share_token)

        fs = self._get_firestore()
        if fs is not None:
            try:
                fs.collection("cases").document(case_id).delete()
            except Exception:
                pass

        bucket = self._get_bucket()
        if bucket is not None:
            for obj_name in (
                f"cases/{case_id}.json",
                f"cases/{case_id}_summary.wav",
                f"uploads/{case_id}/policy.pdf",
            ):
                try:
                    blob = bucket.blob(obj_name)
                    if blob.exists():
                        blob.delete()
                except Exception:
                    pass

        for p in (
            self._local_case_path(case_id),
            self._local_pdf_path(case_id),
            self._local_audio_path(case_id),
        ):
            try:
                if p.exists():
                    p.unlink()
            except Exception:
                pass
