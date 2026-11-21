# 0013 — Staging as a table, one model at a time, and explicit DuckDB memory settings

**Context.** The first full-size `make transform` on Oct (42.3M deduplicated rows) failed four
times with out-of-memory or setting errors at the 4 GB limit. Causes found one at a time:
1. `SET temp_directory` under dbt `settings` is re-applied on every thread's connection, and
   DuckDB refuses to change it after a spill started ("Cannot switch temporary directory").
2. `stg_rees46__events` was a view with `SELECT DISTINCT`; every test re-ran the dedup at once.
3. DuckDB's own thread count defaulted to all cores; per-thread buffers used up the limit before
   anything could spill. (dbt's `threads` only sets how many models run at once.)
4. With 4 dbt threads, `int_sessions_rebuilt`, `dim_products` and `dim_users` ran together and
   shared one 4 GB limit.

**Decision.**
- `stg_rees46__events` is a table (CONTEXT section 4 said view; dedup now runs once).
- `temp_directory`, `memory_limit` and DuckDB `threads: 4` go in `config_options`, applied once
  when the instance is created.
- dbt `threads: 1` for the `local` target, so each model gets the whole 4 GB.

**Consequences.** Staging costs disk (the Oct database is a few GB) and the build is serial.
Measured on Oct: staging 146 s alone; `int_sessions_rebuilt` took 63 s when run alone, but failed
after 678 s when run concurrently with two other heavy models. DuckDB threads are 4, not the 8 in
AGENTS section 5, because 4 is the value shown to work at 4 GB; recorded as a deviation.
