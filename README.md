# ClaimSaathi

**Hindi-first Workmen's Compensation (WC) claims helper for Indian MSME owners at the moment a worker gets injured.**

## What It Does
1. **Policy Reader & Quote Verifier**: Uploads a WC policy PDF, extracts structured policy facts via `gemini-4-hydrogen`, quotes exclusions and the claim notice clause verbatim with page numbers, and verifies every quote deterministically against the PDF page text.
2. **Hindi / Hinglish Intake**: Accepts Hindi or Hinglish incident descriptions (plus optional `hi-IN` Web Speech API voice input and quick-tap chips), extracts structured facts, and asks short Hindi follow-up questions for missing details.
3. **Deterministic Statutory & Schedule Checks (`rules.yaml` + Policy Schedule)**: Uses `gemini-4-neon` with Python function calling (`check_esi_route`, `compute_deadlines`, `list_missing_docs`) plus deterministic schedule headcount/wage checks (`check_wage_and_category`) comparing the worker's category and monthly wage against declared averages (`1.25x` warning threshold, source `Policy schedule p.1`), and exports `.ics` calendar reminders (`📅 रिमाइंडर जोड़ें`).
4. **Draft Claim File, Authority Report, Witness Template, Photo Checklist & Share**: Produces a formal English insurer intimation letter, a conditional Competent Authority report draft (`Code on Social Security, 2020 s.73`, shown only when the 7-day authority deadline triggers), a printable Hindi **"गवाह का बयान" (Witness Statement)** template prefilled from case facts with `[to be filled]` gaps, a 5-line Hindi owner summary (with **"🔊 सुनें"** `gemini-3.8-flash-tts` audio), **"📷 दस्तावेज़ की फोटो"** in-memory document photo scanning + consistency warnings (`date`, `body_part`, `hospital`) + ID masking, a **"📲 ब्रोकर को भेजें"** WhatsApp share link (`https://wa.me/?text=`, owner picks recipient), and an interactive checklist—all marked **DRAFT — Review with your broker** with `[to be filled]` placeholders.

## Architecture
- **Backend / Frontend**: Python 3.12 (tested locally on 3.15) + FastAPI serving a plain HTML/CSS/JS mobile web page (`app/static/`), packaged in `Dockerfile` for Cloud Run (`asia-south1`, `min-instances=0`, `max-instances=3`).
- **AI**: `google-genai` SDK (`store=False` Zero Data Retention) with `MODEL_FAST=gemini-4-hydrogen`, `MODEL_REASON=gemini-4-neon`, and `MODEL_FALLBACK=gemini-3.8-flash` on `503`.
- **Storage & State**: `app/store.py` uses Firestore `(default)` (`asia-south1`, TTL on `cases.expire_at`), automatically falling back to `cases/{case_id}.json` in Cloud Storage (`geminisprint26del-4623-policies`, 24h lifecycle) on Firestore `403 PermissionDenied`, and `.tmp_cases/` when running offline locally.
- **Security**: Dedicated Cloud Run service account (`claimsaathi-run-sa`), Secret Manager (`gemini-api-key`), per-IP rate limiting (`app/rate_limit.py`), zero PII/injury logging (`app/logging_utils.py`).

## Prerequisites
- Google Cloud project `geminisprint26del-4623` (`asia-south1`)
- `gcloud` CLI authenticated (`gcloud auth list`)
- Python 3.12+ and `.env` containing `GEMINI_API_KEY`, `MODEL_FAST`, `MODEL_REASON`, `MODEL_FALLBACK`, `GOOGLE_CLOUD_PROJECT`, `BUCKET`

## Phase 2: Bootstrap Infrastructure
Run the idempotent setup script (via bash / Cloud Shell / Git Bash):

```bash
chmod +x infra/setup.sh
./infra/setup.sh
```

## Phase 3: Run & Verify Locally

### 1. Install dependencies
```powershell
.\.venv\Scripts\pip.exe install -r requirements.txt
```

### 2. Run the Policy Reader eval
```powershell
.\.venv\Scripts\python.exe evals\policy_eval.py
```

### 3. Start the local web app
Set `CLAIMSAATHI_LOCAL_ONLY=1` if you don't have local GCP Application Default Credentials configured:
```powershell
$env:CLAIMSAATHI_LOCAL_ONLY="1"
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8080
```
Open `http://127.0.0.1:8080` (use browser DevTools mobile view ~390px wide).

### 4. 4-Step Demo Walkthrough
1. **Step 1 (पॉलिसी)**: Tap **नमूना पॉलिसी लोड करें (Sample)** (loads `samples/sample_policy.pdf`) or upload a WC policy PDF. Verify insurer, period, 35 workers, 6 verified exclusions (p.3), and 7-day notice clause (p.4).
2. **Step 2 (घटना)**: Enter Hindi/Hinglish text (e.g. Case 1 in `samples/test_cases.md`) or use quick-tap chips / Hindi mic button. Answer any Hindi follow-up questions.
3. **Step 3 (जांच)**: Tap **नियम और कवरेज जांचें** to see the preliminary coverage verdict, deadlines (`s.73`, `s.73(3)`, `s.74(1)`, `s.82(1)`), and required proof.
4. **Step 4 (ड्राफ्ट)**: Tap **ड्राफ्ट क्लेम फाइल बनाएं** to view the 5-line Hindi summary, `[to be filled]` English intimation letter, interactive checklist, **Print / Save PDF**, and **डेटा हटाएं (Delete Session)**.

## Budget Cap
- Hard target: **< \$5.00/month** (scale-to-zero Cloud Run, `--max-instances=3`, free-tier Firestore/GCS/Cloud Build/Artifact Registry, `gemini-4-hydrogen` for heavy text steps).

## Phase 5: Live Cloud Run Deployment
- **Live Public URL (Credit Project `gdp-event-2toivl`, Native Firestore)**: `https://claimsaathi-wdxya4ulzq-el.a.run.app`
- **Public Demo Video**: `https://youtu.be/3FU1DhSHJV4`
- **Region**: `asia-south1` (Mumbai) | **Service Account**: `claimsaathi-run-sa@gdp-event-2toivl.iam.gserviceaccount.com`
- **Previous Hackathon URL** *(temporary account)*: `https://claimsaathi-578832617594.asia-south1.run.app`
- **Scaling**: `--min-instances=0 --max-instances=3 --memory=512Mi --cpu=1`
- **Secret**: `GEMINI_API_KEY=gemini-api-key:latest`

### Build & Deploy Commands
```bash
gcloud builds submit \
  --tag=asia-south1-docker.pkg.dev/geminisprint26del-4623/claimsaathi/claimsaathi:latest \
  --project=geminisprint26del-4623 --quiet .

gcloud run deploy claimsaathi \
  --image=asia-south1-docker.pkg.dev/geminisprint26del-4623/claimsaathi/claimsaathi:latest \
  --region=asia-south1 \
  --project=geminisprint26del-4623 \
  --service-account=claimsaathi-run-sa@geminisprint26del-4623.iam.gserviceaccount.com \
  --set-secrets=GEMINI_API_KEY=gemini-api-key:latest \
  --set-env-vars=MODEL_FAST=gemini-4-hydrogen,MODEL_REASON=gemini-4-neon,MODEL_FALLBACK=gemini-3.8-flash,GOOGLE_CLOUD_PROJECT=geminisprint26del-4623,BUCKET=geminisprint26del-4623-policies \
  --min-instances=0 \
  --max-instances=3 \
  --memory=512Mi \
  --cpu=1 \
  --timeout=120 \
  --port=8080 \
  --allow-unauthenticated \
  --quiet
```

## Phase 4: Tests & Evaluation

### 1. Offline Unit & API Tests (Zero Gemini Calls)
```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```
Covers `rules_engine` thresholds (`3d`, `20d`, `21d`, `death`, leap-year `s.82(1)`), `pdf_verifier` quote verification, `gemini_client` `store=False` + `503` retry/fallback, `store.py` Firestore `403` → GCS fallback, privacy logging, invalid uploads (`400`/`413`), and per-IP rate limiting (`429`).

### 2. Policy Reader & 16-Case Gemini Eval Suite
```powershell
.\.venv\Scripts\python.exe evals\policy_eval.py
.\.venv\Scripts\python.exe evals\eval_suite.py
```
- `evals/policy_eval.py`: **12/12** checks passed, **7/7** quotes verified.
- `evals/eval_suite.py`: **23 cases** (16 core + prompt-injection cases, 4 Batch A cases via `--only-batch-a`, and 3 Batch B photo/consistency/ID-masking cases via `--only-batch-b`).

## Phase 6: CI/CD & Teardown (Lean)
- **CI/CD Pipeline**: [cloudbuild.yaml](cloudbuild.yaml) uses a `_TAG` substitution (default: `latest`), runs all **20** offline `unittest` checks inside the built container (`CLAIMSAATHI_LOCAL_ONLY=1`) as a release gate **before** pushing or deploying, and then deploys `claimsaathi` to Cloud Run (`asia-south1`, `claimsaathi-run-sa`, `gemini-api-key:latest`, `min-instances=0`, `max-instances=3`).
  ```bash
  gcloud builds submit --config=cloudbuild.yaml --project=geminisprint26del-4623 .
  ```
- **Teardown**: [infra/teardown.sh](infra/teardown.sh) removes the Cloud Run service, Artifact Registry repo, Secret Manager secret, service account, and demo GCS objects (pass `--delete-bucket` to also remove the bucket). Alert policies were intentionally skipped for this temporary hackathon project.

## Roadmap v2 Features (All 12 Implemented)
1. **Contract Labour & Principal Employer Check (`s.85`)**: Deterministic flag when a contract worker is injured and no Contractor Extension is endorsed.
2. **Fatal Lump-Sum Direct Deposit Warning (`s.81`)**: Urgent flag warning never to pay cash directly to a deceased worker's family.
3. **Expanded Serious Injury Trigger (`s.73`)**: Triggers 7-day Competent Authority notice on death, `> 20` days off, or fracture/amputation/loss of sight/hearing/limb keywords.
4. **Policy Period Validity & Medical Extension Audit**: Deterministically flags outside-period accidents (overriding `likely_covered` to `likely_excluded`) and checks Medical Expenses Extension status.
5. **Printable Factory Accident Register (`OSH Draft`)**: New Step 4 tab with deterministic prefilled entry, Copy, and standalone Print mode.
6. **Universal Voice Recording Fallback**: `POST /api/cases/{id}/intake/audio` (`MediaRecorder` -> `MODEL_FAST`, strictly in memory, `store=False`, `≤ 8 MB`, magic-byte validation).
7. **7 Indian Languages**: Top selector supports **English, हिंदी, ગુજરાતી, मराठी, தமிழ், ਪੰਜਾਬੀ, বাংলা** with locale-aware voice & `speechSynthesis`.
8. **Pre-Accident Policy Health Check**: `GET /api/cases/{id}/policy/health` scores active dates, contractor extension, medical extension, quote integrity, and low declared average wages (`< ₹12,000` advisory).
9. **Multi-Page Watermarked PDF Dossier**: `GET /api/cases/{id}/draft.pdf` (`fpdf2`) exporting Cover + Verdict + Insurer Letter + conditional `s.73` Report + Witness Statement + Accident Register + Checklist with `DRAFT ONLY` watermark on every page.
10. **Offline-First PWA Service Worker (`/sw.js`)**: Caches static app shell only; strictly bypasses `/api/*`.
11. **Broker Review Handoff (24h Read-Only Link + PIN)**: `POST /api/cases/{id}/share` & `GET /api/share/{token}?pin=...` (`?share=<token>` UI) with SHA-256 PIN hashing and automatic revocation on session delete.
12. **Performance 100 & CI/CD Hardening**: Pure-Python static CSS/JS minifier (`app/static_minifier.py`), non-blocking CSP-safe Google Fonts load, `max-age=2592000` static caching, and GitHub Actions workflow `.github/workflows/ci.yml` (`unittest` + `node --check` + `pip-audit`).

### Production Upgrade Notes
- On a non-temporary GCP project, grant `roles/datastore.user` to the Cloud Run service account so `CaseStore` persists directly in Firestore `(default)` instead of falling back to GCS JSON.
- For multi-instance horizontal scaling beyond hackathon quotas, replace the in-memory `IPRateLimiter` with Redis/Memorystore or Cloud Armor rate-limiting rules.
