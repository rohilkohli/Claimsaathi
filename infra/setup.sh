#!/usr/bin/env bash
# Idempotent infrastructure verification and bootstrap for ClaimSaathi.
# Temporary hackathon project: skips budget/IAM/TTL steps cleanly if permissions are restricted.
set -euo pipefail

PROJECT_ID="geminisprint26del-4623"
REGION="asia-south1"
BUCKET="geminisprint26del-4623-policies"
SA_NAME="claimsaathi-run-sa"
SA_EMAIL="${SA_NAME}@${PROJECT_ID}.iam.gserviceaccount.com"
SECRET_NAME="gemini-api-key"
AR_REPO="claimsaathi"
BUDGET_NAME="claimsaathi-5usd-cap"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
LIFECYCLE_FILE="${SCRIPT_DIR}/lifecycle.json"

log_cmd() {
  local comment="$1"
  local display_cmd="$2"
  echo ""
  echo "# ${comment}"
  echo "+ ${display_cmd}"
}

run_optional() {
  local comment="$1"
  local display_cmd="$2"
  shift 2
  log_cmd "${comment}" "${display_cmd}"
  if ! "$@"; then
    echo "SKIPPED (permission error or unsupported in event project): ${comment}"
    return 0
  fi
}

# 1. Set active project and default Cloud Run region
log_cmd "Set active gcloud project to ${PROJECT_ID}" "gcloud config set project ${PROJECT_ID} --quiet"
gcloud config set project "${PROJECT_ID}" --quiet

log_cmd "Set default Cloud Run region to ${REGION}" "gcloud config set run/region ${REGION} --quiet"
gcloud config set run/region "${REGION}" --quiet

# 2. Re-check pre-enabled APIs and ensure Secret Manager API is enabled
REQUIRED_APIS=(
  "run.googleapis.com"
  "cloudbuild.googleapis.com"
  "artifactregistry.googleapis.com"
  "firestore.googleapis.com"
  "storage.googleapis.com"
  "secretmanager.googleapis.com"
)

log_cmd "Check currently enabled Google Cloud APIs" \
  "gcloud services list --enabled --project=${PROJECT_ID} --format=value(config.name)"
ENABLED_APIS="$(gcloud services list --enabled --project="${PROJECT_ID}" --format="value(config.name)" --quiet || true)"

for api in "${REQUIRED_APIS[@]}"; do
  if echo "${ENABLED_APIS}" | grep -qx "${api}"; then
    echo "OK: API already enabled -> ${api}"
  else
    run_optional "Enable missing API ${api}" \
      "gcloud services enable ${api} --project=${PROJECT_ID} --quiet" \
      gcloud services enable "${api}" --project="${PROJECT_ID}" --quiet
  fi
done

# 3. Re-check Firestore (default) database and enable TTL on cases.expire_at
log_cmd "Verify Firestore (default) database exists" \
  "gcloud firestore databases describe --database=(default) --project=${PROJECT_ID} --format=json(name,locationId,type)"
gcloud firestore databases describe --database="(default)" --project="${PROJECT_ID}" --format="json(name,locationId,type)" --quiet

run_optional "Enable 24h TTL policy on Firestore collection group 'cases' field 'expire_at'" \
  "gcloud firestore fields ttls update expire_at --collection-group=cases --database=(default) --enable-ttl --async --project=${PROJECT_ID} --quiet" \
  gcloud firestore fields ttls update expire_at --collection-group=cases --database="(default)" --enable-ttl --async --project="${PROJECT_ID}" --quiet

# 4. Re-check Cloud Storage bucket and apply 1-day lifecycle rule + public access prevention
log_cmd "Verify Cloud Storage bucket gs://${BUCKET} exists" \
  "gcloud storage buckets describe gs://${BUCKET} --project=${PROJECT_ID} --format=json(name,location)"
gcloud storage buckets describe "gs://${BUCKET}" --project="${PROJECT_ID}" --format="json(name,location)" --quiet

run_optional "Apply 1-day auto-delete lifecycle rule and public access prevention on gs://${BUCKET}" \
  "gcloud storage buckets update gs://${BUCKET} --lifecycle-file=${LIFECYCLE_FILE} --public-access-prevention --project=${PROJECT_ID} --quiet" \
  gcloud storage buckets update "gs://${BUCKET}" --lifecycle-file="${LIFECYCLE_FILE}" --public-access-prevention --project="${PROJECT_ID}" --quiet

# 5. Re-check or create Artifact Registry Docker repository
log_cmd "Check Artifact Registry repository ${AR_REPO} in ${REGION}" \
  "gcloud artifacts repositories describe ${AR_REPO} --location=${REGION} --project=${PROJECT_ID} --format=json(name,format)"
if ! gcloud artifacts repositories describe "${AR_REPO}" --location="${REGION}" --project="${PROJECT_ID}" --format="json(name,format)" --quiet >/dev/null 2>&1; then
  log_cmd "Create Artifact Registry Docker repository ${AR_REPO} in ${REGION}" \
    "gcloud artifacts repositories create ${AR_REPO} --location=${REGION} --repository-format=docker --description='ClaimSaathi container images' --project=${PROJECT_ID} --quiet"
  gcloud artifacts repositories create "${AR_REPO}" \
    --location="${REGION}" \
    --repository-format=docker \
    --description="ClaimSaathi container images" \
    --project="${PROJECT_ID}" \
    --quiet
else
  echo "OK: Artifact Registry repository already exists -> ${AR_REPO}"
fi

# 6. Create dedicated least-privilege Cloud Run service account (idempotent)
log_cmd "Check service account ${SA_EMAIL}" \
  "gcloud iam service-accounts describe ${SA_EMAIL} --project=${PROJECT_ID} --format=json(email)"
if ! gcloud iam service-accounts describe "${SA_EMAIL}" --project="${PROJECT_ID}" --format="json(email)" --quiet >/dev/null 2>&1; then
  log_cmd "Create service account ${SA_NAME}" \
    "gcloud iam service-accounts create ${SA_NAME} --display-name='ClaimSaathi Cloud Run SA' --project=${PROJECT_ID} --quiet"
  gcloud iam service-accounts create "${SA_NAME}" \
    --display-name="ClaimSaathi Cloud Run SA" \
    --project="${PROJECT_ID}" \
    --quiet
else
  echo "OK: Service account already exists -> ${SA_EMAIL}"
fi

# 7. Create Secret Manager secret for GEMINI_API_KEY and add version if none enabled
log_cmd "Check Secret Manager secret ${SECRET_NAME}" \
  "gcloud secrets describe ${SECRET_NAME} --project=${PROJECT_ID} --format=json(name)"
if ! gcloud secrets describe "${SECRET_NAME}" --project="${PROJECT_ID}" --format="json(name)" --quiet >/dev/null 2>&1; then
  log_cmd "Create Secret Manager secret ${SECRET_NAME}" \
    "gcloud secrets create ${SECRET_NAME} --replication-policy=automatic --project=${PROJECT_ID} --quiet"
  gcloud secrets create "${SECRET_NAME}" \
    --replication-policy=automatic \
    --project="${PROJECT_ID}" \
    --quiet
else
  echo "OK: Secret already exists -> ${SECRET_NAME}"
fi

log_cmd "Check for an ENABLED version of ${SECRET_NAME}" \
  "gcloud secrets versions list ${SECRET_NAME} --filter=state:ENABLED --limit=1 --project=${PROJECT_ID} --format=value(name)"
ENABLED_VERSION="$(gcloud secrets versions list "${SECRET_NAME}" --filter="state:ENABLED" --limit=1 --project="${PROJECT_ID}" --format="value(name)" --quiet || true)"

if [[ -z "${ENABLED_VERSION}" ]]; then
  API_KEY_VAL="${GEMINI_API_KEY:-}"
  if [[ -z "${API_KEY_VAL}" && -f "${ROOT_DIR}/.env" ]]; then
    API_KEY_VAL="$(grep -E '^GEMINI_API_KEY=' "${ROOT_DIR}/.env" | head -n 1 | cut -d '=' -f 2- | tr -d '\r\n' || true)"
  else
    API_KEY_VAL="$(printf '%s' "${API_KEY_VAL}" | tr -d '\r\n')"
  fi
  if [[ -n "${API_KEY_VAL}" ]]; then
    log_cmd "Add initial secret version for ${SECRET_NAME} from .env / env (value redacted)" \
      "printf '<REDACTED>' | gcloud secrets versions add ${SECRET_NAME} --data-file=- --project=${PROJECT_ID} --quiet"
    printf '%s' "${API_KEY_VAL}" | gcloud secrets versions add "${SECRET_NAME}" --data-file=- --project="${PROJECT_ID}" --quiet
    unset API_KEY_VAL
  else
    echo "WARNING: No ENABLED version for ${SECRET_NAME} and GEMINI_API_KEY not found in env or .env"
  fi
else
  echo "OK: Secret ${SECRET_NAME} already has ENABLED version(s)."
fi

# 8. Grant least-privilege IAM bindings to the Cloud Run service account
run_optional "Grant Firestore access (roles/datastore.user) to ${SA_EMAIL}" \
  "gcloud projects add-iam-policy-binding ${PROJECT_ID} --member=serviceAccount:${SA_EMAIL} --role=roles/datastore.user --condition=None --quiet" \
  gcloud projects add-iam-policy-binding "${PROJECT_ID}" \
    --member="serviceAccount:${SA_EMAIL}" \
    --role="roles/datastore.user" \
    --condition=None \
    --quiet

run_optional "Grant Cloud Logging writer (roles/logging.logWriter) to ${SA_EMAIL}" \
  "gcloud projects add-iam-policy-binding ${PROJECT_ID} --member=serviceAccount:${SA_EMAIL} --role=roles/logging.logWriter --condition=None --quiet" \
  gcloud projects add-iam-policy-binding "${PROJECT_ID}" \
    --member="serviceAccount:${SA_EMAIL}" \
    --role="roles/logging.logWriter" \
    --condition=None \
    --quiet

run_optional "Grant bucket-scoped GCS access (roles/storage.objectUser) to ${SA_EMAIL}" \
  "gcloud storage buckets add-iam-policy-binding gs://${BUCKET} --member=serviceAccount:${SA_EMAIL} --role=roles/storage.objectUser --project=${PROJECT_ID} --quiet" \
  gcloud storage buckets add-iam-policy-binding "gs://${BUCKET}" \
    --member="serviceAccount:${SA_EMAIL}" \
    --role="roles/storage.objectUser" \
    --project="${PROJECT_ID}" \
    --quiet

run_optional "Grant Secret Manager accessor (roles/secretmanager.secretAccessor) on ${SECRET_NAME} to ${SA_EMAIL}" \
  "gcloud secrets add-iam-policy-binding ${SECRET_NAME} --member=serviceAccount:${SA_EMAIL} --role=roles/secretmanager.secretAccessor --project=${PROJECT_ID} --quiet" \
  gcloud secrets add-iam-policy-binding "${SECRET_NAME}" \
    --member="serviceAccount:${SA_EMAIL}" \
    --role="roles/secretmanager.secretAccessor" \
    --project="${PROJECT_ID}" \
    --quiet

# 9. Best-effort $5 USD monthly budget alert (50%, 90%, 100% thresholds)
log_cmd "Look up billing account linked to ${PROJECT_ID}" \
  "gcloud billing projects describe ${PROJECT_ID} --format=value(billingAccountName)"
BILLING_ACCOUNT="$(gcloud billing projects describe "${PROJECT_ID}" --format="value(billingAccountName)" --quiet 2>/dev/null || true)"
BILLING_ACCOUNT="${BILLING_ACCOUNT#billingAccounts/}"

if [[ -n "${BILLING_ACCOUNT}" ]]; then
  log_cmd "Check if budget ${BUDGET_NAME} already exists" \
    "gcloud billing budgets list --billing-account=${BILLING_ACCOUNT} --filter=displayName:${BUDGET_NAME} --limit=1 --format=value(displayName)"
  EXISTING_BUDGET="$(gcloud billing budgets list --billing-account="${BILLING_ACCOUNT}" --filter="displayName:${BUDGET_NAME}" --limit=1 --format="value(displayName)" --quiet 2>/dev/null || true)"
  if [[ -z "${EXISTING_BUDGET}" ]]; then
    run_optional "Create \$5 USD monthly budget alert with 50%, 90%, 100% thresholds" \
      "gcloud billing budgets create --billing-account=${BILLING_ACCOUNT} --display-name=${BUDGET_NAME} --budget-amount=5USD --calendar-period=month --filter-projects=projects/${PROJECT_ID} --threshold-rule=percent=0.50 --threshold-rule=percent=0.90 --threshold-rule=percent=1.00 --quiet" \
      gcloud billing budgets create \
        --billing-account="${BILLING_ACCOUNT}" \
        --display-name="${BUDGET_NAME}" \
        --budget-amount=5USD \
        --calendar-period=month \
        --filter-projects="projects/${PROJECT_ID}" \
        --threshold-rule=percent=0.50 \
        --threshold-rule=percent=0.90 \
        --threshold-rule=percent=1.00 \
        --quiet
  else
    echo "OK: Budget alert already exists -> ${BUDGET_NAME}"
  fi
else
  echo "SKIPPED (permission error or no billing account access): budget alert ${BUDGET_NAME}"
fi

echo ""
echo "Phase 2 infra bootstrap complete."
