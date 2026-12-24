#!/usr/bin/env bash
# Enable the APIs and create the three service accounts that Terraform grants roles to.
# Usage: GCP_PROJECT_ID=my-project ./ops/setup_gcp.sh
set -euo pipefail

: "${GCP_PROJECT_ID:?Set GCP_PROJECT_ID}"

gcloud services enable \
  storage.googleapis.com \
  bigquery.googleapis.com \
  iam.googleapis.com \
  iamcredentials.googleapis.com \
  --project "$GCP_PROJECT_ID"

for sa in sa-pipeline-dev sa-dbt-dev sa-metabase-dev; do
  if gcloud iam service-accounts describe "$sa@$GCP_PROJECT_ID.iam.gserviceaccount.com" \
       --project "$GCP_PROJECT_ID" >/dev/null 2>&1; then
    echo "exists:  $sa"
  else
    gcloud iam service-accounts create "$sa" --project "$GCP_PROJECT_ID" --display-name "$sa"
    echo "created: $sa"
  fi
done

# Terraform impersonates the pipeline account. Let the current user do that.
ME="$(gcloud config get-value account)"
gcloud iam service-accounts add-iam-policy-binding \
  "sa-pipeline-dev@$GCP_PROJECT_ID.iam.gserviceaccount.com" \
  --member "user:$ME" \
  --role roles/iam.serviceAccountTokenCreator \
  --project "$GCP_PROJECT_ID" >/dev/null
echo "token creator granted on sa-pipeline-dev"
