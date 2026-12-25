# Screenshots

## Metabase dashboards
Data from the BigQuery sandbox, default filters. How to build them: [bi/metabase](../bi/metabase/README.md).

### 1. Executive overview
![Executive overview](images/dashboard.png)

### 2. Sales and products
![Sales and products](images/dashboard-sales.png)

### 3. Customers and marketing
![Customers and marketing](images/dashboard-customers.png)

### 4. Delivery operations
![Delivery operations](images/dashboard-delivery.png)

### 5. Customer experience
![Customer experience](images/dashboard-experience.png)

### 6. Sellers
![Sellers](images/dashboard-sellers.png)

### 7. Finance and payments
![Finance and payments](images/dashboard-finance.png)

### Filtered view
Sales and products, filtered to customers in Rio de Janeiro (RJ).

![Sales filtered to RJ](images/dashboard-filtered.png)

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

## dbt tests
Output of `dbt test` on the local DuckDB target, with the `START` lines left out.

![dbt test output](images/dbt-test.png)
