# Project 1 — E-Commerce Clickstream Lakehouse & Funnel Warehouse

**Dataset:** REES46 "eCommerce behavior data from multi category store" (Kaggle), months `2019-Oct` and `2019-Nov`. Kaggle publishes only these two for this store (see `docs/decisions/0011-two-months-of-data.md`), so weekly retention has about 8 weeks of follow-up.
**Stack:** DuckDB · dbt-duckdb · Dagster (dagster-dbt) · Parquet · **AWS S3 + Glue Catalog + Athena** · Terraform · Evidence.dev (Metabase optional) · GitHub Actions
**AWS:** yes. This is where object storage belongs.

## How it works, in plain English
An online store logged every click: what people viewed, put in their cart and bought. That's 109,950,743 rows across two months (14.7 GB of CSV), far too big to open in Excel or Pandas.
1. **Bronze:** the raw files are converted into a compressed, column-based format (Parquet) split by day. Queries then read only the days and columns they need. Broken rows aren't deleted; they go to a "quarantine" table with a reason (256,761 rows, all with a price of zero or less). Raw rows always equal Bronze plus quarantine, exactly.
2. **Silver:** dbt (SQL with tests) cleans the data: removes 130,635 exact duplicates, fixes types, and groups clicks into visits (a new visit starts after 30 minutes of silence or when the site's own visit id changes). 45 tests run on every build, and building twice gives identical tables.
3. **Gold:** small, ready-to-use tables answer business questions. Where do shoppers drop off? Which carts are abandoned? Do October's new users come back?
4. **Proof:** the same questions are timed on raw CSV vs Parquet vs Gold, and each layer must give exactly the same answer (see Results). The cloud copy (AWS Athena) is written but not yet run.
5. **Dashboard:** a simple website shows the answers, with every number explained (written, not yet built).

*Glossary:* **Parquet**: a columnar file format. **dbt**: tested SQL transformations. **Incremental**: only new days are reprocessed. **Partition**: data split into folders by day so queries can skip what they don't need.

## Problem framing (your interview answer)
"Pandas would need about 4–6 GB of RAM just to load one month, before any join. I built an out-of-core lakehouse. Raw `.csv.gz` is streamed into partitioned Parquet, dbt models it into idempotent incremental marts with data contracts, and the same Parquet is queryable both locally (DuckDB) and serverlessly (Athena on S3). I measured scan-bytes and latency at every layer."

## Architecture (revised)

```
[Kaggle .csv (Oct, Nov)]  ──►  Dagster asset: bronze_events (monthly partition)
        │  DuckDB COPY ... TO PARQUET (PARTITION_BY event_date), streaming, memory_limit='4GB'
        ▼
[Bronze]  data/bronze/event_date=YYYY-MM-DD/*.parquet   (local)  ──sync──►  s3://<bucket>/bronze/
        │  dbt staging: typing, UTC, dedup on (event_time,user_id,product_id,event_type,user_session)
        │                bad rows ──► quarantine (price<=0, null user_session, bad event_type)
        ▼
[Silver]  stg_events, int_user_sessions (LAG gap > 30 min = new session), int_product_category
        ▼
[Gold]    fct_conversion_funnel  (view → cart → purchase, by day/category/brand)
          fct_cart_abandonment
          fct_cohort_retention    (weekly cohorts across Oct–Dec)
          dim_products (SCD2 on price/brand), dim_users
        │   incremental models (merge on unique_key), dbt tests + contracts + source freshness
        ▼
 ┌──────────────┬─────────────────────────────────┐
 ▼              ▼                                 ▼
Evidence.dev  Athena (Glue external tables     benchmarks/report.md
(DuckDB)      over S3 Gold Parquet)             raw CSV vs Parquet vs Gold
```

### Changes from the original plan, and why
- **Dagster replaces Prefect.** `dagster-dbt` maps every dbt model to an asset and every test to an asset check, and it has native monthly partitions and backfills. See CONTEXT.md §4.
- **Two funnel definitions** (any-order vs strict) and **rebuilt 30-min sessions** compared against the provided `user_session`. See CONTEXT.md §5–6.
- **S3 + Athena added.** A "lakehouse" that only lives on a laptop is weak on a resume. Gold Parquet is synced to S3, registered in the Glue Data Catalog, and queried with Athena. Cost: a few GB on S3 is about $0.05/month, and Athena at $5/TB scanned works out to cents for this project. Partitioning plus Parquet turns your benchmark into **real money saved**, which makes a good README line.
- **SCD2 `dim_products`.** Prices change across the two months. dbt snapshots demonstrate slowly changing dimensions.
- **Why not Iceberg?** You can mention it under "future work", or attempt it as a stretch (DuckDB can read Iceberg, and Athena can write it). Don't start with it, because it adds friction without changing the core story.
- **Metabase's DuckDB driver** is community-maintained. If it gives you trouble, use **Evidence.dev** (SQL+Markdown BI, reads DuckDB natively) and write that down in "what broke".

## Hidden traps
| Trap | Handling |
|---|---|
| `category_code` and `brand` are NULL for millions of rows | Keep the rows. Use a `'unknown'` bucket plus an `is_category_missing` flag. Report the % missing per month. |
| Exact duplicate events | Dedup in staging with `QUALIFY row_number() OVER (...) = 1`. Log the dropped count. |
| `event_time` strings end in `UTC` | Parse explicitly to TIMESTAMPTZ. Test that the min/max fall inside the month. |
| Incremental reloads double-count | `unique_key` merge, plus a test that re-running the same month leaves row counts unchanged (idempotency). |
| Kaggle download needs an API token | Download script reads `~/.kaggle/kaggle.json`. Never commit it. |
| Data on C: fills the SSD | All data goes under `D:\Capstone_projects\01-...\data` (gitignored). |

## Benchmarks to report (`benchmarks/report.md`)
Run the same 3 business queries (daily funnel, top abandoned categories, Oct→Nov retention) against:
1. Raw `.csv` with DuckDB `read_csv`
2. Bronze Parquet (partition pruned)
3. Gold mart
4. Athena over S3 Gold (record the "data scanned" bytes and $ cost from the query stats)

Report wall time, bytes scanned and peak RSS for each. Optionally add a **Pandas baseline** on one day of data to show where it falls over.

## Results (generated by `make bench`, never typed by hand)

<!-- bench:start -->

### Benchmark report

Generated by `make bench` from `benchmarks/results/*.json`. Do not edit by hand.

- **median / p95**: wall time over N fresh-process runs, 4 threads, 4 GB memory limit.
- **first run**: the first of the N runs. The OS file cache is not flushed on Windows,
  so every run after a first read is warm. Treat these numbers as warm-cache.
- **layer size**: size of the files on disk for that layer (an upper bound on bytes read).
- **results equal**: the query result is identical to the Gold result (6 decimals).
- Gold queries read pre-built marts. The cost of building them is not included here.

#### daily funnel

| Layer | Median (s) | p95 (s) | First run (s) | Peak RSS (MB) | Layer size (MB) | Rows | Results equal |
|---|---|---|---|---|---|---|---|
| Raw CSV | 90.573 | 107.689 | 73.458 | 4,001 | 13,995.5 | 61 | yes |
| Bronze Parquet | 73.013 | 75.422 | 70.605 | 3,894 | 1,858.0 | 61 | yes |
| Gold DuckDB | 0.010 | 0.014 | 0.014 | 75 | 10,284.3 | 61 | yes |

#### top abandoned categories

| Layer | Median (s) | p95 (s) | First run (s) | Peak RSS (MB) | Layer size (MB) | Rows | Results equal |
|---|---|---|---|---|---|---|---|
| Raw CSV | 17.028 | 17.547 | 17.547 | 1,306 | 13,995.5 | 20 | yes |
| Bronze Parquet | 6.077 | 6.160 | 6.160 | 1,803 | 1,858.0 | 20 | NO |
| Gold DuckDB | 0.013 | 0.020 | 0.020 | 78 | 10,284.3 | 20 | yes |

#### weekly retention

| Layer | Median (s) | p95 (s) | First run (s) | Peak RSS (MB) | Layer size (MB) | Rows | Results equal |
|---|---|---|---|---|---|---|---|
| Raw CSV | 84.401 | 87.336 | 81.465 | 3,988 | 13,995.5 | 28 | yes |
| Bronze Parquet | 73.098 | 73.230 | 72.965 | 3,853 | 1,858.0 | 28 | yes |
| Gold DuckDB | 0.009 | 0.014 | 0.014 | 75 | 10,284.3 | 28 | yes |

<!-- bench:end -->

Ingest counts, NULL rates, quarantine reasons, session agreement and funnel rates come from the full-data run and are recorded in [`docs/PROGRESS.md`](docs/PROGRESS.md) first, then copied here.

## Key numbers, each defined in one sentence
- **Cart rate (any order):** of visits with a product view, the share that also added something to the cart: 9.86%.
- **Purchase rate (any order):** of visits with an add-to-cart, the share that also bought: 40.40%.
- **Strict cart rate:** of shopper-product pairs that were viewed, the share added to the cart within 24 hours of a view: 3.68%.
- **Purchases with no cart:** share of buying visits with no add-to-cart event at all: 33.06% (Oct 53.7%, Nov about 16%).
- **Week-1 retention:** share of a week's new users who are active again the next week: 23.03% (pooled over 6 cohorts; the first data week is excluded because it mixes in returning users).
- **Session agreement:** share of the site's own visit ids that fall inside exactly one 30-minute visit: 98.23%.

All from `docs/PROGRESS.md` (measured 2026-11-21).

## Cost actually spent
AWS: $0.00 so far (nothing applied). Other: $0.00.

## What broke
See "What broke / decisions taken" in [`docs/PROGRESS.md`](docs/PROGRESS.md).

## Sessions (each one is a single chat; full plan in AGENTS.md §6)
1. **Local lakehouse:** scaffold, download, Bronze + quarantine, dbt Silver/Gold with tests, minimal Dagster.
2. **Prove, show, publish:** benchmarks, Evidence.dev dashboard (UI/UX skills), S3 + Athena (torn down the same day), README story.

**Cost:** ≤ $0.50 total (₹0 if you skip the AWS part).

## Done when
- [x] `make data ingest transform test bench` work end to end on the full data (`make setup` from a fresh clone not tried)
- [ ] `make aws-up` / `make aws-down` (Terraform) creates and destroys all cloud resources: written and validated, not applied
- [ ] Benchmark table with real numbers (done, N=2) and a dashboard screenshot (dashboard not built yet)
- [ ] CI green (not pushed yet); ADRs 0001-0009 and 0011-0013 written
