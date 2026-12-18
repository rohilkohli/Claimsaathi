# ClaimSaathi

**Hindi-first Workmen's Compensation (WC) claims helper for Indian MSME owners at the moment a worker gets injured.**

## What It Does
1. **Policy Reader & Quote Verifier**: Uploads a WC policy PDF, extracts structured policy facts via `gemini-4-hydrogen`, quotes exclusions and the claim notice clause verbatim with page numbers, and verifies every quote deterministically against the PDF page text.
2. **Hindi / Hinglish Intake**: Accepts Hindi or Hinglish incident descriptions (plus optional `hi-IN` Web Speech API voice input), extracts structured facts, and asks short Hindi follow-up questions for missing details.
3. **Deterministic Statutory Checks & Verdict**: Uses `gemini-4-neon` with Python function calling (`check_esi_route`, `compute_deadlines`, `list_missing_docs`) backed by `rules.yaml` (Code on Social Security, 2020, effective 21 Nov 2025). Never relies on LLM date math or threshold guesses.
4. **Draft Claim File**: Produces a formal English intimation letter to the insurer, a 5-line Hindi owner summary, and a document checklist—clearly marked **DRAFT — Review with your broker** with missing values shown as `[to be filled]`.

## Architecture
- **Backend / Frontend**: Python 3.12 + FastAPI serving a single plain HTML/CSS/JS mobile web page (`app/`), deployed to Cloud Run (`asia-south1`, `min-instances=0`, `max-instances=3`).
- **AI**: `google-genai` SDK (`store=False` Zero Data Retention) with `MODEL_FAST=gemini-4-hydrogen`, `MODEL_REASON=gemini-4-neon`, and `MODEL_FALLBACK=gemini-3.8-flash` on `503`.
- **Storage & State**: Cloud Storage (`geminisprint26del-4623-policies`, 24h auto-delete lifecycle) + Firestore `(default)` (`asia-south1`, TTL on `cases.expire_at`).
- **Security**: Dedicated Cloud Run service account (`claimsaathi-run-sa`), Secret Manager (`gemini-api-key`), per-IP rate limiting, zero PII/injury logging.

## Prerequisites
- Google Cloud project `geminisprint26del-4623` (`asia-south1`)
- `gcloud` CLI authenticated (`gcloud auth list`)
- Python 3.12+ (for local development) and `.env` containing `GEMINI_API_KEY`, `MODEL_FAST`, `MODEL_REASON`, `MODEL_FALLBACK`, `GOOGLE_CLOUD_PROJECT`, `BUCKET`

## Phase 2: Bootstrap Infrastructure
Run the idempotent setup script (via bash / Cloud Shell / Git Bash):

```bash
chmod +x infra/setup.sh
./infra/setup.sh
```

What `infra/setup.sh` configures:
- Sets `core/project=geminisprint26del-4623` and `run/region=asia-south1`
- Verifies required APIs and enables `secretmanager.googleapis.com`
- Verifies Firestore `(default)` and enables TTL on `cases.expire_at`
- Applies [infra/lifecycle.json](infra/lifecycle.json) (1-day delete) + public access prevention to `gs://geminisprint26del-4623-policies`
- Creates Artifact Registry Docker repo `claimsaathi` in `asia-south1`
- Creates service account `claimsaathi-run-sa` and Secret Manager secret `gemini-api-key`
- Applies least-privilege IAM bindings and attempts a \$5 USD budget alert (skipping gracefully on event-project permission errors; see [DECISIONS.md](DECISIONS.md))

## Budget Cap
- Hard target: **< \$5.00/month** (scale-to-zero Cloud Run, `--max-instances=3`, free-tier Firestore/GCS/Cloud Build/Artifact Registry, Flash-class `gemini-4-hydrogen` for heavy text steps).

## Local Run, Tests, Deploy & Demo
- *Phase 3*: Local run instructions & sample flow walkthrough (upcoming)
- *Phase 4*: Automated unit tests & ≥ 15-case Gemini eval suite (upcoming)
- *Phase 5*: Live Cloud Run deployment & public mobile URL (upcoming)
- *Phase 6*: Cloud Logging/Monitoring, `cloudbuild.yaml`, and `infra/teardown.sh` (upcoming)
