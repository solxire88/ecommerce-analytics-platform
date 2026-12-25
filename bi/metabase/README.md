# Metabase dashboard

Sales dashboard on the `mart_olist` tables in BigQuery. Every chart is defined in `build_dashboard.py`, so change the code and run it again.

![Dashboard](../../docs/images/dashboard.png)

## Before you start
- The marts exist in BigQuery. See the sandbox steps in [docs/guides/setup.md](../../docs/guides/setup.md).
- A service account `sa-metabase-dev` with `roles/bigquery.jobUser` on the project and read access on `mart_olist` only.
- Its JSON key saved as `credentials/sa-metabase-dev.json` (ignored by git).

## Run
From the repository root:

```bash
docker compose -f bi/metabase/docker-compose.yml up -d
export GCP_PROJECT_ID=<your-project-id>
export METABASE_BQ_KEY_FILE=credentials/sa-metabase-dev.json
export METABASE_ADMIN_EMAIL=admin@example.com
export METABASE_ADMIN_PASSWORD=<choose-a-strong-password>
python bi/metabase/build_dashboard.py
```
Open the address the script prints and sign in with the same email and password.

Stop it with `docker compose -f bi/metabase/docker-compose.yml down`. Sandbox tables expire after 60 days, so rebuild them with dbt if the charts turn empty.
