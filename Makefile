.PHONY: help install lint test dbt-parse up down logs ingest load dbt-run dbt-test

DATE ?= $(shell date +%F)

help:
	@echo "Olist Data Platform"
	@echo ""
	@echo "  make install    create the Python environment"
	@echo "  make lint       run ruff"
	@echo "  make test       run the Python tests"
	@echo "  make dbt-parse  check the dbt project compiles"
	@echo "  make up         start Postgres and Airflow"
	@echo "  make down       stop the stack"
	@echo "  make logs       follow Airflow scheduler logs"
	@echo "  make ingest     Postgres to GCS      (DATE=YYYY-MM-DD)"
	@echo "  make load       GCS to BigQuery      (DATE=YYYY-MM-DD)"
	@echo "  make dbt-run    build all dbt models"
	@echo "  make dbt-test   run all dbt tests"

install:
	./ops/setup_env.sh

lint:
	ruff check pipelines orchestration tests

test:
	pytest tests orchestration/airflow/tests -q

dbt-parse:
	cd transformation/dbt && dbt parse --profiles-dir .

up:
	docker compose up -d --build

down:
	docker compose down

logs:
	docker compose logs -f airflow-scheduler

ingest:
	python pipelines/postgres_to_gcs.py --date $(DATE)

load:
	python pipelines/load_gcs_to_bq.py --date $(DATE)

dbt-run:
	cd transformation/dbt && dbt run --profiles-dir .

dbt-test:
	cd transformation/dbt && dbt test --profiles-dir .
