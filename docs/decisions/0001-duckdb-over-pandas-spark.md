# 0001 — DuckDB over Pandas, Polars and Spark for ingest and transform

**Context.** One month of raw CSV is several GB. Loading it into Pandas is exactly the failure this
project exists to avoid. The laptop has 24 GB RAM shared with other work, so DuckDB is capped at
4 GB.

**Decision.** DuckDB streams the CSV with an explicit schema and writes Parquet; the same engine
runs the dbt models and the benchmarks. One tool means one set of SQL semantics everywhere.

**Consequences.** Out-of-core with bounded memory (spills to `data/tmp`). Single writer: dbt and the
dashboard cannot write or refresh at the same time. Spark would add a cluster for no gain at this
size; the Parquet could move to Spark or Trino unchanged if data outgrew one node.
