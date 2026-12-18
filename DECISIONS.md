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
| Project IAM (`roles/datastore.user`, `roles/logging.logWriter`) | **SKIPPED (Permission Error)** | Temporary event project denied `projects:setIamPolicy` for `devstar4623@gcplab.me`. **Mitigation for Phase 3/5**: Check in Phase 5 whether `claimsaathi-run-sa` can write to Firestore or if the app should gracefully fall back to in-memory/GCS case state on `403 PermissionDenied` from Firestore so the live Cloud Run demo never breaks. |
| \$5 USD Budget Alert (`50%`, `90%`, `100%`) | **SKIPPED (Permission Error / API Disabled)** | `billingbudgets.googleapis.com` is disabled and `devstar4623@gcplab.me` lacks billing account IAM on `billingAccounts/019339-F397EE-C0779D`. **Mitigation**: Enforce `--max-instances=3` on Cloud Run and per-IP rate limiting in FastAPI. |
