# PROGRESS — 01-clickstream-lakehouse

The handoff file between chats. Read it first in every session, and update it at the end of every session.

| Session | Status | Date | Notes |
|---|---|---|---|
| 1 | **Core done on full data** (Oct + Nov 2019). CI push not done (needs your OK). | 2026-11-21 | Exit checks below, with log files |
| 2 | Benchmarks done (N=2, see below). Dashboard written but **never built**. AWS **not applied** (needs your OK). | 2026-11-21 | See "Not done" |

## Session 1 exit checklist (evidence in `data/logs/`)
- [x] **Ingest twice, identical.** Oct: counts, quarantine reasons and all 31 partition hashes identical (`ingest_Oct_run{1,2}.log`). Nov: same for all 30 partitions (`ingest_Nov_run{1,2}.log`). Peak RSS: Oct 4,284 / 4,297 MB, Nov 3,874 / 3,544 MB (DuckDB limit 4 GB; the Oct process peak is slightly above it). Ingest time: Oct 48.6 / 65.5 s, Nov 67.3 / 68.1 s.
- [x] **`make transform` 0 errors, second run identical.** `transform_run3_clean.log`: PASS=45 WARN=0 ERROR=0, 570 s. Row counts and content hashes of all 10 models identical across a full-refresh build, a normal build and the clean build (`snapshot_run1/2/3.json`, `snapshot_dimprod_a/b.json`). Note: in the first two builds `dim_products` failed out of memory and was fixed (ADR 0013, "What broke"); it was then rebuilt twice with identical content.
- [x] **`make test` green locally**: ruff, mypy, 10 pytest tests, dbt CI target PASS=45 (fixture).
- [ ] **CI green after push**: not pushed. Pushing needs your OK.
- [x] **PROGRESS facts** below; CONTEXT section 2 "(verify)" items replaced with measured values.

## Measured facts (Oct + Nov 2019, measured 2026-11-21)
Sources: `data/logs/ingest_*.log`, `data/logs/facts_all.json`, `data/logs/facts_Oct.json`, `data/logs/e3.json`.

**Rows and reconciliation (exact)**

| Month | Raw | Bronze | Quarantine | Duplicates (Bronze minus staging) | Staging |
|---|---|---|---|---|---|
| 2019-Oct | 42,448,764 | 42,380,091 | 68,673 | 30,217 | 42,349,874 |
| 2019-Nov | 67,501,979 | 67,313,891 | 188,088 | 100,418 | 67,213,473 |
| Total | 109,950,743 | 109,693,982 | 256,761 | 130,635 | 109,563,347 |

- **Quarantine by reason:** `non_positive_price` only (68,673 Oct, 188,088 Nov). Every other rule rejected 0 rows.
- **NULL and flag rates (share of staged events), Oct / Nov:** no brand 14.27% / 13.42%; no category 31.82% / 32.40%; no provided session id 2 rows / about 10 rows; events from flagged bot users 0.006% / 0.062%; price above 2,000: 0.54% / 0.54%. The bot rule (over 1,000 events by one user in a day) flags 14 of 5,315,274 users.
- **Entities:** 5,315,274 users; 205,415 products, 39.4% with more than one distinct price. Revenue 505,126,293.44 (store currency, sum of purchase prices).
- **Mart rows:** funnel_daily 61, session_funnel 122, cart_abandonment 5,634, cohort_retention 28, dim_users 5,315,274, dim_products 205,415, dq_quality_monthly 2, dq_quarantine 2.
- **E3, session agreement** (pure 30-minute sessions against provided ids, as CONTEXT E3 specifies): 98.23% of 22,995,676 provided ids lie inside exactly one gap session; 84.46% of 18,746,061 gap sessions contain at most one provided id (67.60% of events). Hypothesis (over 95% of events) **not met**. This supports the combined rule (ADR 0004).
- **E4, two funnels** (both months): any-order cart rate 9.86%, purchase rate 40.40% (23,489,759 sessions with a view). Strict cart rate 3.68%, purchase rate 40.85% (56,207,099 user-product pairs). By month (any-order): Oct 6.08% / 50.73%, Nov 12.40% / 37.01%.
- **Purchasing sessions with no cart event:** 33.06% overall; Oct 53.70%, Nov about 16.3%. This is a large month-to-month change, measured but not investigated (ADR 0005).
- **Retention (weekly, 7 cohorts from 2019-10-07 to 2019-11-18):** week 1: 23.03%, week 2: 19.27%, week 3: 19.13%, week 4: 20.78%, week 5: 21.60%, week 6: 18.61% (pooled over cohorts).
- **Top abandoned categories by value:** electronics (53.3% of carts abandoned), unknown (66.7%), appliances (62.3%), computers (64.1%), furniture (69.3%).
- **Benchmarks:** `benchmarks/report.md` (generated; copied into the README by `make bench`).

## Not done (honest list)
1. **Dashboard** (`dashboards/`): written, never installed, built or viewed. So the impeccable polish pass, accessibility review and screenshots are not done. First run: `make dashboard`.
2. **AWS:** Terraform validates; nothing planned or applied. `make aws-plan` then, **with your OK**, apply, `make publish -- --yes`, `athena-bench`, parity and `make aws-down` the same day. Spend so far: $0.00.
3. **CI on GitHub:** not pushed (needs your OK).
4. **Benchmarks at N=2, not N=5:** the first N=5 run (1,257 s) exposed a bug in the benchmark's own raw and Bronze queries (dedup on 7 of 9 columns, so 2 queries returned different results from Gold). It was fixed and re-run with N=2 to fit the time box. Re-run `make bench` (N=5, about 21 minutes) for final numbers.
5. Fresh-clone `make setup test` not tried.

## Next step (exact first action for the next chat)
1. `make bench` (N=5) to replace the N=2 numbers.
2. `make dashboard`, fix any Evidence component errors, then the impeccable polish, `design:accessibility-review` and screenshots into `dashboards/`.
3. Ask the human about AWS, then `make aws-plan`.

## Explain it in 5 sentences (update each session)
1. A store logged 110 million views, add-to-carts and purchases over two months; the raw files are 14.7 GB, too big for normal tools.
2. DuckDB streams them into compressed daily Parquet (Bronze) in about a minute per month, and puts 256,761 unusable rows (zero or negative prices) into a quarantine table with a reason, so every raw row is accounted for.
3. dbt removes 130,635 exact duplicates, rebuilds visits with a 30-minute rule, and builds tested summary tables (Gold); 45 tests pass, and rebuilding gives identical results.
4. The same three questions are timed on raw CSV, Bronze and Gold, and must return identical answers on every layer.
5. One in three purchasing visits has no add-to-cart event, so we report two funnels; about 23% of new users come back the following week.

## What broke / decisions taken
- The plan assumed 3 months as `.csv.gz`; Kaggle has 2 months as `.csv` (ADR 0011).
- `kaggle ... --quiet` stalled silently at 0 bytes; without `--quiet` the download works. Two downloads at once starve each other.
- First dupes reconciliation test used `group by all` with only `count(*)` selected (grouped everything). Fixed.
- Incremental dbt models with contracts need `on_schema_change` set.
- `--project-dir dbt` does not change directory; the Makefile does `cd dbt`.
- **Full-size dbt failed five ways before it passed** (ADR 0013): `temp_directory` under dbt `settings` cannot be re-applied after a spill; staging as a view re-ran dedup in every test (OOM); DuckDB used all 20 cores and exhausted 4 GB before spilling; concurrent heavy models shared 4 GB; `median(price)` in `dim_products` cannot spill at 109M rows (replaced by `avg_price`). Fixes: staging is a table, `config_options` with `threads: 4`, dbt `threads: 1`.
- **E3 first measured the wrong way** (against the combined rule, which is circular, as CONTEXT warned). Re-measured against pure gap sessions.
- **Benchmark raw/Bronze queries deduplicated on 7 columns instead of 9**, so daily funnel and top abandoned categories differed from Gold. The marts were right; the benchmark SQL was wrong. Fixed and re-run.
- Metric interpretations made precise in ADR 0012.

## Money spent
- AWS: $0.00 · Other: $0.00
