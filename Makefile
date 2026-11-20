# All commands run from the repo root. Needs: uv, make.
MONTHS ?= 2019-Oct 2019-Nov
MONTH ?= 2019-Oct
DBT = cd dbt && uv run dbt
DBT_ARGS = --profiles-dir .
CI_DATA = data/tmp/ci
CI_VARS = {bronze_glob: ../data/tmp/ci/bronze/*/*.parquet, quarantine_glob: ../data/tmp/ci/quarantine/*.parquet}

.PHONY: setup data ingest transform test bench run dashboard lint-sql aws-plan aws-up publish athena-bench aws-down

setup:
	uv sync
	uv run pre-commit install
	$(DBT) deps $(DBT_ARGS)

data:
	uv run python -m ingestion.cli data --months $(MONTHS)

ingest:
	uv run python -m ingestion.cli ingest --month $(MONTH)

transform:
	$(DBT) build $(DBT_ARGS)

test:
	uv run ruff check .
	uv run ruff format --check .
	uv run mypy
	uv run pytest -q
	uv run python -m ingestion.cli ingest --month 2019-Oct --file tests/fixtures/events_sample.csv.gz --data-dir $(CI_DATA)
	$(DBT) build $(DBT_ARGS) --target ci --full-refresh --vars "$(CI_VARS)"

bench:
	uv run python -m benchmarks.run
	uv run python -m benchmarks.inject_readme

run:
	$(DBT) parse $(DBT_ARGS)
	uv run dagster dev -m orchestration.definitions

dashboard:
	cd dashboards && npm install && npm run sources && npm run dev

lint-sql:
	uv run sqlfluff lint dbt/models

aws-plan:
	cd infra/terraform && terraform init -input=false && terraform plan -input=false

aws-up:
	@echo "STOP: ask the human before terraform apply. Then run: cd infra/terraform && terraform apply"

publish:
	uv run python -m benchmarks.publish

athena-bench:
	uv run python -m benchmarks.athena

aws-down:
	uv run python -m benchmarks.aws_down
