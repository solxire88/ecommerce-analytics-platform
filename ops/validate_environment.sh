#!/usr/bin/env bash
# Check that local tools and settings are in place. Run from the repository root.
fail=0

check_cmd() {
  if command -v "$1" >/dev/null 2>&1; then echo "ok       $1"; else echo "MISSING  $1"; fail=1; fi
}
check_var() {
  if [ -n "${!1:-}" ]; then echo "ok       $1"; else echo "NOT SET  $1"; fail=1; fi
}
check_file() {
  if [ -e "$1" ]; then echo "ok       $1"; else echo "MISSING  $1"; fail=1; fi
}

echo "Tools"
for c in docker python3 gcloud terraform; do check_cmd "$c"; done

echo "Files"
check_file .env
check_file transformation/dbt/profiles.yml
check_file data/raw_csv

if [ -f .env ]; then
  set -a; source .env; set +a
fi

echo "Settings"
for v in GCP_PROJECT_ID GCS_BUCKET_RAW BQ_DATASET_RAW POSTGRES_DB POSTGRES_USER POSTGRES_PASSWORD \
         AIRFLOW_DB_USER AIRFLOW_DB_PASSWORD AIRFLOW_ADMIN_USERNAME AIRFLOW_ADMIN_PASSWORD \
         AIRFLOW_FERNET_KEY AIRFLOW_SECRET_KEY; do
  check_var "$v"
done

if [ "$fail" -ne 0 ]; then echo; echo "Some checks failed."; exit 1; fi
echo; echo "All checks passed."
