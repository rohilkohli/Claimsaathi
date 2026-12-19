# ClaimSaathi — Architectural Decisions & Trade-offs

## Phase 1: Design Decisions

1. **Build Type — FastAPI Web App + Gemini Function Calling (Not ADK)**
   - **Choice**: Python 3.12 + FastAPI serving a single plain HTML/CSS/JS mobile web page, using the unified `google-genai` SDK (`>=3.8.0,<4`) with explicit Python function calling.
   - **Why**: ClaimSaathi is a guided 4-step user workflow (Policy Upload → Hindi Intake → Deterministic Checks & Verdict → Draft Claim File) with zero autonomous external actions. Skipping ADK removes framework overhead, lowers cold-start latency on Cloud Run, and keeps costs well under the \$5/month cap.

2. **Gemini API Key, Model Routing & Zero Data Retention**
   - **Choice**: Standard AI Studio (Gemini Developer API) key (`genai.Client(api_key=...)`) with `store=False` on every call; `MODEL_FAST` (`gemini-4-hydrogen`) for policy reading, Hindi/Hinglish intake, and draft generation; `MODEL_REASON` (`gemini-4-neon`) strictly for coverage verdict + tool calling; retry once on `503`, then fallback to `MODEL_FALLBACK` (`gemini-3.8-flash`).
   - **Why**: Balances speed/cost with reasoning quality while enforcing Zero Data Retention (no injury narratives or policy PDFs stored server-side by Gemini).
   - **Trade-off**: Because `store=False` disables server-side conversation state (`previous_interaction_id`), the app explicitly passes conversation history and tool-call turns in each request.

3. **Policy Schema Alignment with `samples/expected.json`**
   - **Choice**: Standardized extracted policy field names to `insurer_name`, `policy_number`, `insured_name`, `period_from`, `period_to`, `employees_covered` (total count), `employee_categories`, `extensions`, `exclusions`, `claim_notice_days`, `claim_notice_clause`, and `claim_contact`.
   - **Why**: Matches `samples/expected.json` directly so Phase 4 evaluation runs without brittle field-mapping adapters.

4. **Deterministic Statutory Rules (`rules.yaml`) & "Serious Injury" Threshold**
   - **Choice**: All statutory rules from the **Code on Social Security, 2020** (in force 21 Nov 2025) live in `rules.yaml` with exact section citations (`s.73(3)` ESIC route, `s.74(1)` 3-day disablement waiting period, `s.73` 7-day competent-authority notice, `s.82(1)` 2-year claim limitation). "Serious injury" for the 7-day authority report is defined in `rules.yaml` as `death` or `expected_days_off > 20`, evaluated deterministically by `compute_deadlines` in Python—never by Gemini.
   - **Why**: Prevents LLM date math and legal-threshold hallucinations while keeping statutory citations auditable.

5. **Handling Real Insurer Wordings (`samples/real/`)**
   - **Choice**: Real public policy wordings in `samples/real/` (git-ignored, used for extra policy-reader testing only) cite the repealed *Employee's Compensation Act, 1923*. ClaimSaathi quotes the policy's own wording verbatim with page verification while continuing to cite the *Code on Social Security, 2020* for statutory checks and deadlines.

6. **Privacy, Ephemeral Storage & Public Demo Abuse Protection**
   - **Choice**: Anonymous UUIDv4 sessions (no login), GCS 1-day auto-delete lifecycle (`infra/lifecycle.json`), Firestore TTL on `cases.expire_at`, zero PII/injury/PDF logging, Cloud Run `--max-instances=3`, and per-IP rate limiting.

---

## Phase 2: Infrastructure Bootstrap Results (`geminisprint26del-4623`)

Executed against `geminisprint26del-4623` (`asia-south1`) using account `devstar4623@gcplab.me`:

| Resource / Step | Status | Notes |
| :--- | :--- | :--- |
| Pre-enabled APIs (`run`, `cloudbuild`, `artifactregistry`, `firestore`, `storage`) | **Verified** | Already enabled. |
| Secret Manager API (`secretmanager.googleapis.com`) | **Enabled** | Required to store `gemini-api-key`. |
| Firestore `(default)` in `asia-south1` | **Verified** | `FIRESTORE_NATIVE`. |
| Firestore TTL (`cases.expire_at`) | **Issued (`CREATING`)** | `gcloud firestore fields ttls update expire_at --collection-group=cases --enable-ttl` accepted and provisioning asynchronously. |
| Cloud Storage bucket `gs://geminisprint26del-4623-policies` | **Updated** | Applied 1-day Delete lifecycle (`infra/lifecycle.json`) and enforced `public_access_prevention`. |
| Artifact Registry repo `claimsaathi` (`asia-south1`, Docker) | **Created** | Ready for Phase 5 Cloud Run image pushes. |
| Service Account `claimsaathi-run-sa@geminisprint26del-4623.iam.gserviceaccount.com` | **Created** | Dedicated least-privilege SA (not using default Compute SA). |
| Secret `gemini-api-key` + version `1` | **Created (`enabled`)** | Loaded from local `.env` via stdin (key never printed). |
| Bucket IAM (`roles/storage.objectUser` on `gs://geminisprint26del-4623-policies`) | **Granted** | Bound to `claimsaathi-run-sa`. |
| Secret IAM (`roles/secretmanager.secretAccessor` on `gemini-api-key`) | **Granted** | Bound to `claimsaathi-run-sa`. |
| Project IAM (`roles/datastore.user`, `roles/logging.logWriter`) | **SKIPPED (Permission Error)** | Temporary event project denied `projects:setIamPolicy` for `devstar4623@gcplab.me`. **Mitigation**: `app/store.py` uses Firestore first and automatically falls back to `cases/{case_id}.json` in GCS on `403 PermissionDenied` (logging once without case data). `roles/logging.logWriter` is skipped because Cloud Run captures stdout/stderr logs natively. |
| \$5 USD Budget Alert (`50%`, `90%`, `100%`) | **SKIPPED (Permission Error / API Disabled)** | `billingbudgets.googleapis.com` is disabled and `devstar4623@gcplab.me` lacks billing account IAM on `billingAccounts/019339-F397EE-C0779D`. **Mitigation**: Enforce `--max-instances=3` on Cloud Run and per-IP rate limiting in `app/rate_limit.py`. |

---

## Phase 3: Local Build Implementation Notes

1. **`google-genai` Interactions API with `store=False` (ZDR)**:
   - Verified on `google-genai==3.11.1` with standard AI Studio key: `client.interactions.create(..., store=False)` supports structured JSON (`response_format`), `MODEL_FAST` (`gemini-4-hydrogen`), `MODEL_REASON` (`gemini-4-neon`), and `MODEL_FALLBACK` (`gemini-3.8-flash`).
   - Because `store=False` disables `previous_interaction_id`, `app/gemini_client.py` executes a stateless multi-turn tool loop by passing serialized `step.model_dump(exclude_none=True)` objects (including `thought` signatures and `function_call` steps) plus `function_result` steps back in `input`.
2. **Pure-Python PDF Verification (`pypdf`)**:
   - Chosen over C-extension PDF parsers so `requirements.txt` installs cleanly on both Python 3.12 (Cloud Run container) and local Python 3.15 without compilation.
   - `app/pdf_verifier.py` normalizes ligatures, smart quotes, dashes, hyphenated line breaks, and whitespace per 1-based page; pages with `< 20` characters trigger multimodal PDF attachment in `app/policy_reader.py` and mark quotes `unverified_scanned_page` for manual broker review.
3. **Hard Statutory Invariants in `app/checker.py`**:
   - Even after `MODEL_REASON` runs tool calling, `app/checker.py` re-computes `check_esi_route`, `compute_deadlines`, and `list_missing_docs` deterministically from `rules.yaml` and enforces `esic_route` (`s.73(3)`), `<=3` day waiting-period exclusion (`s.74(1)`), and alcohol/intoxication medical-proof guardrails so prompt injection cannot override law rules.

---

## Phase 5: Cloud Run Deployment & Live Verification

- **Live Service**: `https://claimsaathi-578832617594.asia-south1.run.app` (revision `claimsaathi-00001-mgc`, `asia-south1`, `min-instances=0`, `max-instances=3`, SA `claimsaathi-run-sa@geminisprint26del-4623.iam.gserviceaccount.com`).
- **Store Backend Used Live**: **GCS fallback (`gcs_json_fallback`)** — confirmed via Cloud Logging (`{"event": "store_fallback", "reason": "PermissionDenied", "store_backend": "gcs_json_fallback"}`) and GCS object `gs://geminisprint26del-4623-policies/cases/16956a8b-4d10-4980-8b9e-5081c10d5501.json`. Because `roles/datastore.user` could not be granted on the temporary event project in Phase 2, Firestore returned `PermissionDenied` and `CaseStore` automatically persisted cases in GCS (which has a 1-day delete lifecycle). If organisers later grant `roles/datastore.user` to `claimsaathi-run-sa`, Firestore will automatically take over on the next container instance.
- **Health Path Note**: Google Frontend (GFE) intercepts `/healthz` at the edge with HTTP 404 before reaching Cloud Run; added `@app.get("/health")` alongside `@app.get("/healthz")` in `app/main.py` and redeployed.
- **Live-Test UI & Extraction Polish (`claimsaathi-00003-s7f`)**: Added `insured_address` extraction to `PolicyExtraction` + draft letter, formatted `intimation_letter_en` as a multi-paragraph business letter in normal body font, added `DD-MM-YYYY` UI date formatting + Hindi severity labels (`मामूली / गंभीर / मृत्यु / अस्पष्ट`), separated `CitedClause.kind` (`law` `"📘 कानून"`, `policy_schedule` `"✓ शेड्यूल"`, `policy_quote`), added per-question follow-up inputs with `"जवाब भेजें"`, and added the Step 3 nearest-deadline red banner.

---

## Phase 4 & Lean Phase 6 Results

- **Offline Unit & API Tests (`tests/test_app.py`)**: **12/12 passed** (`python -m unittest discover -s tests -v`).
- **Gemini Eval Suite (`evals/eval_suite.py`)**: **16/16 passed** in 1 single sequential run (**4/4** baseline cases, boundary cases `3d`/`4d`/`20d`/`21d`/`death`, and **3/3** prompt-injection cases).
- **Lean Phase 6 Scope**: Added [cloudbuild.yaml](cloudbuild.yaml) (updated with `_TAG` default `latest` so manual `gcloud builds submit --config=cloudbuild.yaml` works without CI trigger vars) and [infra/teardown.sh](infra/teardown.sh); alert policies skipped as requested for the temporary hackathon project.
- **Hindi Audio Summary (`gemini-3.8-flash-tts`, `claimsaathi-00004-bn4`)**: `app/tts.py` uses `genai.Client(api_key=..., http_options={"api_version": "v1beta"})` because `gemini-3.8-flash-tts` + `SpeechMetadata` / `SpeechConfig` require `v1beta` on standard AI Studio API keys (default `v1` rejects `speechConfig`). Audio is generated lazily only when the owner taps **"🔊 सुनें"** and cached per case in GCS (`cases/{case_id}_summary.wav`, 1-day lifecycle) + browser blob cache (`X-Audio-Cache: MISS` → `HIT`).
- **Batch A Features (`claimsaathi-00005-v9n`)**:
  - Added conditional Competent Authority report draft (`app/drafter.py`, `s.73`) gated strictly on `AUTHORITY_NOTICE_7D` (`"Format may differ by state; confirm with your broker."`).
  - Added RFC 5545 `.ics` download (`app/calendar_ics.py`, `GET /api/cases/{id}/deadlines.ics`) with `TRIGGER:-P1D` and `TRIGGER:PT0S` alarms and zero worker PII.
  - Added client-side `"📲 ब्रोकर को भेजें"` (`https://wa.me/?text=`) so the owner selects the recipient and the app sends nothing.
  - Added deterministic `check_wage_and_category` in `app/rules_engine.py` (`avg = annual / count / 12`, warning at `> 1.25x` or unmatched category, source `"Policy schedule p.1"`), without calculating compensation.
- **Batch B Features (`claimsaathi-00006-5t2`)**:
  - Added in-memory document photo scanning (`app/doc_photo.py`, `POST /api/cases/{id}/documents/photo`, `MODEL_FAST`, `store=False`) with magic-byte validation (`JPEG`/`PNG`/`WebP`, ≤ 8 MB) and zero GCS image persistence (`uploads/{id}/` holds `policy.pdf` only).
  - Server-side `scrub_id_numbers` enforces ID masking (at most `XXXX-` + last 4 characters) even if an ID card is uploaded.
  - Deterministic `check_doc_consistency` compares `document_date`, canonical `injured_body_part` (+ laterality), and `hospital_name` against incident intake, showing the Hindi mismatch warning with both values.
  - Confirmed **"🔊 सुनें"** (`gemini-3.8-flash-tts`, lazy on-tap synthesis + per-case GCS WAV cache) remains live from `claimsaathi-00004-bn4`.
- **Batch C Feature (`claimsaathi-00007-vn8`)**:
  - Added a deterministic Hindi printable **"गवाह का बयान (Witness Statement)"** template (`build_witness_statement_hi` in `app/drafter.py`, `ClaimPack.witness_statement_hi` in `app/schemas.py`), prefilled from verified case facts (`insured_address` when `on_premises=True`, worker name/role, `DD-MM-YYYY` date, time, hospital, policy number) with `[to be filled]` gaps for witness details, observation, and signature line (`print-witness-only` print mode in `app/static/styles.css` + `app/static/app.js`). Zero extra Gemini calls required; photo extraction also fills hospital/worker/date `[to be filled]` gaps in the witness template.
- **Full-SDLC Hardening & Enterprise UX Polish**:
  - Added `GZipMiddleware`, strict security headers (`CSP`, `HSTS`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`), differentiated `Cache-Control` (`max-age=86400` on static/favicon, `no-store` on `/api/*`), `/favicon.ico` (eliminating console 404), `/robots.txt`, and PWA `manifest.webmanifest` + JSON-LD `WebApplication` schema.
  - Added corporate **EN / हिंदी** top switcher, **Accessibility & Screen Reader** popover (`window.speechSynthesis`, text scaling, High Contrast Mode, skip links, `#sr-announcer`), interactive 3-scenario SVG Hero Preview, animated Bento architecture pipeline, voice equalizer, drag-and-drop PDF upload, safe delete & keyboard-shortcuts `<dialog>` modals (`1–4`, `L`, `A`, `?`, `Esc`), offline banner, live checklist readiness meter, and `.txt` draft pack download.
  - Added a mandatory containerized `unittest` release gate in `cloudbuild.yaml` (20 tests run inside the built image before pushing/deploying; `Dockerfile` keeps `tests/` out of the runtime image).

## Roadmap v2 Decisions (All 12 Features)
1. **Pure-Python Minifier (`app/static_minifier.py`)**: Serves minified `/static/styles.css` and `/static/app.js` with `max-age=2592000` and in-memory caching without adding a Node/bundler step to the Docker image, keeping readable source files intact in git.
2. **CSP-Safe Non-Blocking Fonts**: Loaded Google Fonts dynamically via `app.js` instead of inline `onload` handlers so `script-src 'self'` remains strictly enforced with zero CSP violations.
3. **`fpdf2` Multi-Page Watermarked PDF**: Pure-Python wheel works on both local Python 3.15 and Cloud Run Python 3.12 with Latin-1 sanitization (`_pdf_safe`) so Devanagari/emoji characters never crash PDF generation.
4. **Broker Share Token Lookup Across Dual Backends**: Stores `shares/{token}` (containing `{case_id, pin_hash, expires_at}`) in the same `CaseStore` backend (Firestore → GCS fallback → local tmp), avoiding GCS bucket scans and revoking automatically when a case is deleted.
5. **Production Upgrade Path**: On permanent projects, bind `roles/datastore.user` for native Firestore persistence and move per-IP rate limiting to Memorystore Redis or Cloud Armor.
