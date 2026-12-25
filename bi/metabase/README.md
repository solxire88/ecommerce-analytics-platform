# Metabase dashboards

Seven dashboards on the `mart_olist` tables in BigQuery, one per audience. They are defined in code, so change the code and run it again.

| Dashboard | Question | Filters |
|---|---|---|
| 1. Executive overview | Is the marketplace growing, and is service keeping up? | order date, customer state |
| 2. Sales and products | What sells, and which categories need attention? | order date, customer state, category |
| 3. Customers and marketing | Who buys, do they come back, where and when? | order date, customer state |
| 4. Delivery operations | Are we keeping delivery promises, and what breaks them? | order date, customer state |
| 5. Customer experience | How satisfied are customers, and what goes with bad reviews? | order date, customer state |
| 6. Sellers | Which sellers carry the business, and which need help? | seller state |
| 7. Finance and payments | How do customers pay, and what was paid on failed orders? | order date, customer state |

The dates default to January 2017 to August 2018, because the months around that hold very few orders.

![Executive overview](../../docs/images/dashboard.png)

Screenshots of all seven are in [docs/screenshots.md](../../docs/screenshots.md). Terms such as GMV and late are defined in the [data dictionary](../../docs/architecture/data-dictionary.md#definitions).

## Files

| File | Job |
|---|---|
| `dashboards.py` | Every dashboard, card and SQL query. The only file to edit for a content change |
| `cards.py` | `Card`, `Dashboard`, filters, number formats, chart settings |
| `client.py` | Calls to the Metabase REST API |
| `build_dashboard.py` | Creates or updates everything, then runs every card and exits 1 if one fails or is empty |

Items are matched by name in the collection "Olist analytics", so a second run updates them. Items removed from the code are archived. A card with filters must read one table in backticks, without an alias.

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
The script waits for the warehouse tables and takes a few minutes. Open the addresses it prints and sign in with the same email and password.

Stop it with `docker compose -f bi/metabase/docker-compose.yml down`. Sandbox tables expire after 60 days, so rebuild them with dbt if the charts turn empty.

Metabase remembers the last filter values you picked on each dashboard. Clear a filter to return to all values.
