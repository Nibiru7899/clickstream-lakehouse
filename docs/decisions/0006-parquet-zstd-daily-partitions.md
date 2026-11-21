# 0006 — Parquet with zstd and daily Hive partitions

**Context.** Queries are mostly by day and use a few columns of nine.

**Decision.** Bronze is Parquet, zstd-compressed, Hive-partitioned by UTC `event_date`, with
1,000,000-row row groups. Gold exports for Athena use the same format.

**Evidence (from `benchmarks/results/*.json`, field `layer_size_mb`, 2026-11-21).** The two raw
CSVs are 13,995.5 MB; Bronze for the same rows is 1,858.0 MB, about 0.13 of the CSV size, in 61
daily folders. The Gold DuckDB file is 10,284.3 MB, but that figure is the whole database,
including the staging and sessions tables (109.6M rows each), not just the small marts the Gold
queries read. So the Gold "layer size" overstates what a Gold query touches.

**Consequences.** Partition pruning on day filters and column pruning on every query. Timing
comparisons are in `benchmarks/report.md`.
