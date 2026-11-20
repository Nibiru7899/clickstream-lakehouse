# 0006 — Parquet with zstd and daily Hive partitions

**Context.** Queries are mostly by day and use a few columns of nine.

**Decision.** Bronze is Parquet, zstd-compressed, Hive-partitioned by UTC `event_date`, with
1,000,000-row row groups. Gold exports for Athena use the same format.

**Consequences.** Partition pruning on day filters and column pruning on every query. Roughly 60
daily folders per two months is small enough for the file system.

**Evidence.** Pending: size ratio against the raw CSV and the effect on the benchmark queries,
both from `benchmarks/results/*.json` after the full run. Nothing is quoted before then.
