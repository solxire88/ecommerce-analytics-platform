FROM apache/airflow:2.10.3-python3.11

USER root
RUN apt-get update && apt-get install -y gcc git && apt-get clean

USER airflow

COPY requirements/airflow.txt /tmp/requirements-airflow.txt
RUN pip install --no-cache-dir -r /tmp/requirements-airflow.txt

COPY requirements/dbt.txt /tmp/requirements-dbt.txt
RUN pip install --no-cache-dir -r /tmp/requirements-dbt.txt
