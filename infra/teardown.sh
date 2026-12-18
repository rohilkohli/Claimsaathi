#!/usr/bin/env bash
# Teardown script for ClaimSaathi GCP resources created in Phases 2 and 5.
# Leaves pre-existing bucket intact unless --delete-bucket is passed.
set -euo pipefail

PROJECT_ID="geminisprint26del-4623"
REGION="asia-south1"
SERVICE_NAME="claimsaathi"
AR_REPO="claimsaathi"
SA_NAME="claimsaathi-run-sa"
SA_EMAIL="${SA_NAME}@${PROJECT_ID}.iam.gserviceaccount.com"
SECRET_NAME="gemini-api-key"
BUCKET="geminisprint26del-4623-policies"
DELETE_BUCKET="${1:-}"

run_cleanup() {
  local comment="$1"
  local display_cmd="$2"
  shift 2
  echo ""
  echo "# ${comment}"
  echo "+ ${display_cmd}"
  if ! "$@"; then
    echo "SKIPPED (already deleted or permission restricted): ${comment}"
    return 0
  fi
}

# 1. Delete Cloud Run service
run_cleanup "Delete Cloud Run service ${SERVICE_NAME} in ${REGION}" \
  "gcloud run services delete ${SERVICE_NAME} --region=${REGION} --project=${PROJECT_ID} --quiet" \
  gcloud run services delete "${SERVICE_NAME}" --region="${REGION}" --project="${PROJECT_ID}" --quiet

# 2. Delete Artifact Registry Docker repository
run_cleanup "Delete Artifact Registry repository ${AR_REPO} in ${REGION}" \
  "gcloud artifacts repositories delete ${AR_REPO} --location=${REGION} --project=${PROJECT_ID} --quiet" \
  gcloud artifacts repositories delete "${AR_REPO}" --location="${REGION}" --project="${PROJECT_ID}" --quiet

# 3. Delete Secret Manager secret
run_cleanup "Delete Secret Manager secret ${SECRET_NAME}" \
  "gcloud secrets delete ${SECRET_NAME} --project=${PROJECT_ID} --quiet" \
  gcloud secrets delete "${SECRET_NAME}" --project="${PROJECT_ID}" --quiet

# 4. Delete dedicated Cloud Run service account
run_cleanup "Delete service account ${SA_EMAIL}" \
  "gcloud iam service-accounts delete ${SA_EMAIL} --project=${PROJECT_ID} --quiet" \
  gcloud iam service-accounts delete "${SA_EMAIL}" --project="${PROJECT_ID}" --quiet

# 5. Remove demo objects from Cloud Storage bucket
run_cleanup "Remove uploaded policy PDFs from gs://${BUCKET}/uploads/" \
  "gcloud storage rm gs://${BUCKET}/uploads/** --project=${PROJECT_ID} --quiet" \
  gcloud storage rm "gs://${BUCKET}/uploads/**" --project="${PROJECT_ID}" --quiet

run_cleanup "Remove fallback case JSON objects from gs://${BUCKET}/cases/" \
  "gcloud storage rm gs://${BUCKET}/cases/** --project=${PROJECT_ID} --quiet" \
  gcloud storage rm "gs://${BUCKET}/cases/**" --project="${PROJECT_ID}" --quiet

if [[ "${DELETE_BUCKET}" == "--delete-bucket" ]]; then
  run_cleanup "Delete Cloud Storage bucket gs://${BUCKET} recursively" \
    "gcloud storage rm --recursive gs://${BUCKET}/ --project=${PROJECT_ID} --quiet" \
    gcloud storage rm --recursive "gs://${BUCKET}/" --project="${PROJECT_ID}" --quiet
fi

echo ""
echo "Teardown complete."
