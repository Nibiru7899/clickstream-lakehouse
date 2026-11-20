# Project 1 — E-Commerce Clickstream Lakehouse & Funnel Warehouse

**Dataset:** REES46 "eCommerce behavior data from multi category store" (Kaggle), months `2019-Oct` and `2019-Nov`. Kaggle publishes only these two for this store (see `docs/decisions/0011-two-months-of-data.md`), so weekly retention has about 8 weeks of follow-up.
**Stack:** DuckDB · dbt-duckdb · Dagster (dagster-dbt) · Parquet · **AWS S3 + Glue Catalog + Athena** · Terraform · Evidence.dev (Metabase optional) · GitHub Actions
**AWS:** yes. This is where object storage belongs.

## How it works, in plain English
An online store logged every click: what people viewed, put in their cart and bought. That's roughly 110 million rows across two months (verify: the exact count is recorded in `docs/PROGRESS.md` after ingest), far too big to open in Excel or Pandas.
1. **Bronze:** the raw files are converted into a compressed, column-based format (Parquet) split by day. Queries then read only the days and columns they need. Broken rows aren't deleted; they go to a "quarantine" table with a reason.
2. **Silver:** dbt (SQL with tests) cleans the data: removes duplicates, fixes types, and groups clicks into visits (sessions).
3. **Gold:** small, ready-to-use tables answer business questions. Where do shoppers drop off? Which carts are abandoned? Do October's new users come back?
4. **Proof:** the same questions are timed on raw CSV vs Parquet vs Gold to show how much faster and cheaper each layer is. The Gold tables are also queried in the cloud (AWS Athena) for a few cents.
5. **Dashboard:** a simple website shows the answers, with every number explained.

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

_Not run on the full data yet. `make bench` fills this section from `benchmarks/results/*.json`._

<!-- bench:end -->

Ingest counts, NULL rates, quarantine reasons, session agreement and funnel rates come from the full-data run and are recorded in [`docs/PROGRESS.md`](docs/PROGRESS.md) first, then copied here.

## Cost actually spent
AWS: $0.00 so far (nothing applied). Other: $0.00.

## What broke
See "What broke / decisions taken" in [`docs/PROGRESS.md`](docs/PROGRESS.md).

## Sessions (each one is a single chat; full plan in AGENTS.md §6)
1. **Local lakehouse:** scaffold, download, Bronze + quarantine, dbt Silver/Gold with tests, minimal Dagster.
2. **Prove, show, publish:** benchmarks, Evidence.dev dashboard (UI/UX skills), S3 + Athena (torn down the same day), README story.

**Cost:** ≤ $0.50 total (₹0 if you skip the AWS part).

## Done when
- [ ] `make setup data ingest transform test bench` works end to end
- [ ] `make aws-up` / `make aws-down` (Terraform) creates and destroys all cloud resources
- [ ] Benchmark table with real numbers, and a dashboard screenshot in the README
- [ ] CI green, plus ADRs: why DuckDB, why dbt incremental, why S3+Athena
