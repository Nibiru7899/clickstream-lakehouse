# PROGRESS — 01-clickstream-lakehouse

The handoff file between chats. Read it first in every session, and update it at the end of every session.

| Session | Status | Date | Notes |
|---|---|---|---|
| 1 | code done and tested on the fixture; **full-data run pending** (download in progress) | 2026-11-20 | See "State" below |
| 2 | harness, Terraform, dashboard source and ADRs written; none run on real data | 2026-11-20 | Needs Session 1 data first |

## State (what is verified and what is not)
Verified by command output on 2026-11-20 (fixture only, 9,987 rows):
- `make test` green in about 14 s: ruff, ruff format, mypy --strict (5 files), pytest (3 passed), `dbt build --target ci` (38 of 38 pass: 8 models, generic and dbt_expectations tests, 2 singular reconciliation tests, contracts on 6 marts).
- Ingest on the fixture: raw 9,987 = bronze 9,982 + quarantine 5 (invalid_event_type 1, non_positive_price 2, null_user_id 1, unparseable_event_time 1). A rerun gives identical partition hashes.
- dbt full-refresh and a following incremental run both pass all 38 checks.
- Benchmark smoke run on the fixture: all 3 queries return identical results on raw, Bronze and Gold. (Fixture timings are meaningless; none are quoted.)
- Dagster definitions load: asset `bronze/events` feeds the 8 dbt models.
- `terraform validate` passes ("configuration is valid"); no plan, no apply.
- After the first commit: ruff, mypy and 10 pytest tests pass (added tests for the report, README injection, manifest and download skip).

**Written but never run** (CPU kept free on request, so these are "implemented, not verified"):
- Two new dbt models, `fct_dq_quality_monthly` and `fct_dq_quarantine`, and the `quarantine_glob` var. The CI target and `make test` have not been re-run since adding them, so run `make test` first and fix any contract mismatch.
- Evidence dashboard in `dashboards/` (5 pages, config with the reference palette). Not installed, built or viewed; component props written from memory of the Evidence docs. The impeccable polish pass, accessibility review and screenshots are still to do once it renders.
- ADRs 0001 to 0009 (0004, 0005, 0006 say "evidence pending"), `benchmarks/inject_readme.py` and the README results markers.
- `make dashboard`, `make run` (now runs `dbt parse` first).

**Not done:**
- Nothing has run on real data. The Oct zip is downloaded (1.73 GB); it still needs unzipping, and Nov has not been downloaded. No row counts, NULL rates, session agreement or funnel rates exist yet (E3, E4).
- Idempotency, peak RSS and `make transform` twice on a full month; `make bench` on full data.
- AWS: Terraform not applied. `publish`, `athena-bench` and `aws-down` refuse to run without `--yes`; never run.
- `infra/terraform/.terraform.lock.hcl` is untracked; commit it.
- Work since the first commit is uncommitted (AGENTS §0: ask first).

## Next step (exact first action for the next chat)
0. `make test` (confirms the two new dbt models and contracts build on the fixture).
1. `make data` (unzips the finished Oct zip, then downloads Nov). Run one download at a time. Note: `make data` unzips the full 5.7 GB CSV, a disk-heavy step.
2. `make ingest MONTH=2019-Oct` twice (background, log to `data/logs/`); compare counts and partition hashes; note peak RSS.
3. `make transform` twice; record mart row counts. Then measure and replace "(verify)" values in CONTEXT §2.

## Measured facts (replace CONTEXT "(verify)" items here first)
- Kaggle dataset `mkechinov/ecommerce-behavior-data-from-multi-category-store` has only `2019-Oct.csv` (5,668,612,855 bytes) and `2019-Nov.csv` (9,006,762,395 bytes) as plain CSV (source: `kaggle datasets files`, 2026-11-20). See ADR 0011.

## Explain it in 5 sentences (update each session)
1. A store logged every view, cart and purchase; the raw files are too big to open with normal tools.
2. We stream them with DuckDB into compressed daily Parquet (Bronze) and send unusable rows to a quarantine table with a reason, so no row is silently lost.
3. dbt removes exact duplicates, rebuilds sessions with a 30-minute rule, and builds tested summary tables (Gold).
4. The same three questions are timed on raw CSV, Bronze and Gold, and answers must be identical on every layer.
5. (To finish after the full-data run: measured speed-ups, funnel rates and cost.)

## What broke / decisions taken
- The plan assumed 3 months as `.csv.gz`; Kaggle has 2 months as `.csv`. Decision: use 2 months (ADR 0011). Docs corrected.
- `kaggle ... --quiet` stalled silently at 0 bytes; rerun with progress output works. Do not run a second download in parallel (it also starves `terraform init` and `uv`).
- First version of the dupes reconciliation test used `group by all` with only `count(*)` selected, which grouped everything into one group and failed. Fixed by grouping on explicit columns; the data was fine.
- dbt incremental models with contracts must set `on_schema_change` to `fail` or `append_new_columns`.
- `--project-dir dbt` does not change directory, so relative `../data` paths broke; the Makefile now does `cd dbt`.
- Metric interpretations made precise in ADR 0012.

## Money spent
- AWS: $0.00 · Other: $0.00
