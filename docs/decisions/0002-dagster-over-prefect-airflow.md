# 0002 — Dagster over Prefect and Airflow

**Context.** The pipeline is monthly-partitioned raw files feeding dbt models with tests.

**Decision.** Dagster with one monthly-partitioned `bronze/events` asset feeding the dbt assets via
`dagster-dbt`. Each dbt model becomes an asset and each dbt test an asset check.

**Consequences.** The asset graph is the lineage picture for the README. Backfills are native.
Prefect would run dbt as one opaque task; Airflow is heavy on Windows. The Dagster layer stays
thin on purpose: business logic lives in `ingestion/` and `dbt/`.
