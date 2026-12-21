# ClaimSaathi

**Voice-first Workmen's Compensation (WC) claims compliance copilot for Indian MSMEs.**

[![Live Demo](https://img.shields.io/badge/Live_App-Cloud_Run-1A5FD0?style=flat-square)](https://claimsaathi-467777709309.asia-south1.run.app)
[![Demo Video](https://img.shields.io/badge/Demo_Video-YouTube-B3261E?style=flat-square)](https://youtu.be/3FU1DhSHJV4)
[![Lighthouse](https://img.shields.io/badge/Lighthouse_Mobile-100%2F100%2F100%2F100-1E7A46?style=flat-square)](#verified-results)
[![CI](https://img.shields.io/badge/Tests-26%2F26_Passing-1E7A46?style=flat-square)](#local-development--testing)

- **Live App**: https://claimsaathi-467777709309.asia-south1.run.app *(Cloud Run · `asia-south1` · native Firestore)*
- **Demo Video (2m 18s)**: https://youtu.be/3FU1DhSHJV4
- **Repository**: https://github.com/rohilkohli/Claimsaathi

---

## Why ClaimSaathi?

When a worker is injured on a small Indian factory floor, the owner faces complex English insurance policies and strict statutory deadlines under the **Code on Social Security, 2020** (in force since **21 Nov 2025**, replacing the *Employee's Compensation Act, 1923*) — usually from a budget Android phone, in Hindi or a regional language.

ClaimSaathi turns that stressful moment into a **verbatim-verified, broker-ready draft claim pack in under 2 minutes**, without hallucinating dates, legal thresholds, or policy clauses.

---

## What It Does (4-Step Workflow)

| Step | What Happens | Engine |
| :--- | :--- | :--- |
| **1. Policy Reader & Health Audit** | Uploads any WC policy PDF (or built-in sample). Extracts insurer details, policy period, insured address, declared wages/headcount, extensions, exclusions, and claim notice clause. Verifies every quote word-for-word against its PDF page and runs a **Pre-Accident Policy Health Check** (`s.85` contractor cover, medical extension, expiry, quote integrity, low declared wage advisory). | `gemini-4-hydrogen` + deterministic `pypdf` Quote Verifier (`app/pdf_verifier.py`) |
| **2. Multilingual Voice / Text Intake** | Owner speaks or types in Hindi, Hinglish, English, or regional languages (Web Speech API + universal **in-memory `MediaRecorder`** audio fallback `≤ 8 MB`). Structures incident facts and asks short follow-ups with dedicated answer boxes. | `gemini-4-hydrogen` (`store=False`, RAM-only audio) |
| **3. Deterministic Statutory Checks** | Runs explicit Python tools (`check_esi_route`, `compute_deadlines`, `list_missing_docs`) backed by `rules.yaml` plus schedule wage/category and policy-period audits. Outputs a preliminary verdict (`likely_covered`, `unclear`, `likely_excluded`, `esic_route`), countdown rings, source pills, and `.ics` calendar export. | `gemini-4-neon` + Python tool invariants (zero LLM date math) |
| **4. Draft Claim Pack & Broker Handoff** | Generates a formal English insurer intimation letter, conditional `s.73` Competent Authority notice, 5-line Hindi summary with on-tap **`🔊 सुनें`** audio, printable Hindi **Witness Statement** & **OSH Factory Accident Register**, in-memory **Photo Checklist** (ID masking + mismatch alerts), **watermarked multi-page PDF dossier**, WhatsApp link, and **24h PIN-protected Read-Only Broker Share Link**. | `gemini-4-hydrogen` + `gemini-3.8-flash-tts` + `fpdf2` |

### Statutory Rules Enforced (`rules.yaml`)
- **`s.73(3)`** — ESIC-covered worker routes to **ESIC Form 12**, stopping the WC flow.
- **`s.74(1)`** — Disablement of `≤ 3` days triggers the waiting-period exclusion.
- **`s.73`** — Death, `> 20` days off, or fracture / amputation / permanent loss of sight, hearing, or limb on premises triggers a **7-day Competent Authority notice** deadline.
- **`s.81`** — Fatal cases trigger an urgent warning **never to pay cash directly** to the family (must deposit with the Competent Authority).
- **`s.82(1)`** — 2-year formal claim limitation (leap-year safe).
- **`s.85`** — Flags injured contract workers when no Contractor Extension is endorsed on the policy.

---

## How It Works (Architecture)

```mermaid
flowchart LR
    U["MSME Owner (Mobile / Desktop PWA)"] --> CR["Cloud Run: FastAPI + Static HTML/JS"]
    CR --> H["gemini-4-hydrogen (Policy, Intake, Audio, Photo, Draft)"]
    CR --> N["gemini-4-neon (Coverage Reasoning + Tool Calling)"]
    CR --> T["gemini-3.8-flash-tts (Hindi Summary Audio)"]
    CR --> V["Deterministic Core (pypdf Verifier + rules.yaml + fpdf2)"]
    CR --> FS["Firestore (default) (24h TTL: cases & shares)"]
    CR --> CS["Cloud Storage (1-day lifecycle: PDF & TTS cache)"]
    CR --> SM["Secret Manager (GEMINI_API_KEY)"]
```

- **Tiered Resilience**: `35s`/`45s` per-call timeouts, retries once on `503`/timeout, then falls back to `gemini-3.8-flash`.
- **Dual Responsive UI**: Dedicated small-screen **Mobile App View** (`≤ 767px`: 5-tab bottom dock, 2×2 quick launcher, slide-up Case Dossier sheet) alongside a full **Desktop Showcase & Workspace** (`≥ 768px`), across **7 Indian languages** (**EN, हिंदी, ગુજરાતી, मराठी, தமிழ், ਪੰਜਾਬੀ, বাংলা**).
- **Offline-First & Fast**: Service Worker (`/sw.js`) caches the app shell only (bypasses `/api/*`), pure-Python CSS/JS minifier (`app/static_minifier.py`), GZip, `max-age=2592000` static caching, and strict CSP/HSTS headers.
- **Low Cost**: Scales to zero (`--min-instances=0`, `--max-instances=3`, `512Mi`, `1 CPU`) — built to stay well under **$5/month**.

---

## Strict Safety & Privacy Guardrails
- **Drafts only**: Every document, PDF page, register, and broker share view carries a **DRAFT ONLY — Review with your broker** banner. ClaimSaathi **never** sends claims externally.
- **No legal advice or payout math**: Never calculates rupee compensation amounts or issues final coverage decisions.
- **Zero Data Retention**: Every Gemini call passes `store=False`. Structured logs strip all worker PII, injury narratives, and PDF text.
- **Ephemeral & In-Memory**: Uploaded document photos and voice clips stay strictly in RAM (`del` after use, never saved to disk or GCS); ID numbers are masked to last 4 digits (`XXXX-1234`). Stored cases/PDFs auto-expire within **24 hours**.

---

## Verified Results
| Check | Score |
| :--- | :--- |
| Policy Reader Eval (`evals/policy_eval.py`) | **12/12** checks passed (**7/7** quotes verbatim-verified) |
| Coverage & Prompt-Injection Eval (`evals/eval_suite.py`) | **16/16** passed (resists adversarial PDF & owner injections) |
| Automated CI/CD Release Gate (`tests/test_app.py`) | **26/26** passing inside Docker before every Cloud Run deploy |
| Live Mobile Lighthouse | **Performance 100 · Accessibility 100 · Best Practices 100 · SEO 100** |
| Live E2E (`claimsaathi-prod-2026`, `claimsaathi-00002-9z6`) | Full `policy → health → intake → check → draft → draft.pdf` verified on native Firestore + Gemini 4 (`fallback_used=False`) |

---

## Local Development & Testing

```powershell
# 1. Install dependencies
.\.venv\Scripts\pip.exe install -r requirements.txt

# 2. Configure .env (GEMINI_API_KEY, MODEL_FAST, MODEL_REASON, MODEL_FALLBACK, MODEL_TTS)

# 3. Run offline unit & API test suite (zero Gemini calls)
.\.venv\Scripts\python.exe -m unittest discover -s tests -v

# 4. Run Gemini eval suites (optional, uses API quota)
.\.venv\Scripts\python.exe evals\policy_eval.py
.\.venv\Scripts\python.exe evals\eval_suite.py

# 5. Start locally without GCP credentials
$env:CLAIMSAATHI_LOCAL_ONLY="1"
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8080
```

## Deploy to Google Cloud

```bash
# Bootstrap project infra (idempotent; accepts target PROJECT_ID)
./infra/setup.sh claimsaathi-prod-2026

# Build, run containerized 26-test gate, push, and deploy to Cloud Run
gcloud builds submit --config=cloudbuild.yaml --project=claimsaathi-prod-2026 .

# Teardown (optional)
./infra/teardown.sh
```

CI/CD is also mirrored in [`.github/workflows/ci.yml`](.github/workflows/ci.yml) (`compileall`, `unittest`, `node --check` on raw & minified JS, and `pip-audit`).

---

## Repository Structure

```text
app/
  main.py              # FastAPI routes, security headers, GZip, minified static serving
  policy_reader.py     # PDF parsing + Gemini 4 policy extraction
  pdf_verifier.py      # Deterministic verbatim page-level quote verifier
  intake.py            # Hindi/Hinglish text + in-memory audio intake
  rules_engine.py      # Statutory tools (s.73/73(3)/74(1)/81/82(1)/85) & health audit
  checker.py           # Coverage verdict + hard anti-injection invariants
  drafter.py           # Letters, Hindi summary, witness & OSH register templates
  doc_photo.py         # In-memory photo scanning, ID masking & consistency checks
  pdf_export.py        # Multi-page watermarked PDF claim dossier (fpdf2)
  tts.py               # On-tap Hindi speech synthesis (gemini-3.8-flash-tts)
  store.py             # Firestore primary -> GCS JSON -> local tmp fallback
  gemini_client.py     # store=False client, timeouts, 503/timeout fallback
  static/              # Plain HTML/CSS/JS (7 languages, mobile dock, PWA sw.js)
rules.yaml             # Single source of truth for Code on Social Security, 2020 rules
tests/test_app.py      # 26 offline unit & API tests
evals/                 # Policy & coverage/prompt-injection eval suites
infra/                 # setup.sh, lifecycle.json, teardown.sh
cloudbuild.yaml        # Build -> containerized test gate -> Cloud Run deploy
```

See [DECISIONS.md](DECISIONS.md) for architecture choices and trade-offs.
