# Screenshots

## Metabase dashboard
Data from the BigQuery sandbox. How to build it: [bi/metabase](../bi/metabase/README.md).

![Metabase dashboard](images/dashboard.png)

## Airflow
These show the DAG list and task order. They are not screenshots of pipeline runs.

![DAG list](images/airflow-dags.png)

| `olist_master` | `olist_ingestion` |
|---|---|
| ![master](images/airflow-master.png) | ![ingestion](images/airflow-ingestion.png) |

| `olist_load_bq` | `olist_dbt` |
|---|---|
| ![load](images/airflow-load-bq.png) | ![dbt](images/airflow-dbt.png) |

## dbt docs
Generated with the local DuckDB target.

![Lineage graph](images/dbt-lineage.png)

![Model page](images/dbt-docs.png)
