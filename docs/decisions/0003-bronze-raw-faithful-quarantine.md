# 0003 — Bronze stays raw-faithful; dedup in staging; quarantine with reasons

**Context.** Silent row loss makes every later number unexplainable.

**Decision.** Every raw row is classified once. Rows breaking a hard rule (unparseable time,
invalid event type, missing or non-numeric ids, invalid or non-positive price) go to
`data/quarantine/<month>.parquet` with a `reject_reason`. The rest go to Bronze typed but otherwise
untouched, duplicates included. Deduplication and flags (brand missing, price outlier, bot user)
happen in dbt staging.

**Consequences.** `raw = bronze + quarantine` is checked on every ingest, and
`bronze = stg + dupes` by a dbt test that counts duplicates by a different route. Flags never drop
rows. Changing a quarantine rule needs human approval because it changes every downstream number.
