# CONTEXT.md — 01-clickstream-lakehouse (engineering design doc)

> Status: Session 1 measured values replace the earlier **(verify)** items in section 2 (source: `docs/PROGRESS.md`, measured 2026-11-21 on Oct + Nov 2019). Items still marked **(verify)** elsewhere in this file are not yet measured.

---

## 1. Problem, users, scope

**Problem.** An e-commerce marketplace emits about 100M+ behavioral events per month (view / cart / purchase). The business wants trustworthy answers to:
1. Where in the funnel do users drop off, by category, brand, day and price band?
2. How much revenue is lost to cart abandonment, and for which products?
3. Do users acquired in month M come back in M+1 and M+2 (retention)?
4. Can these queries be answered cheaply and quickly, without a warehouse bill or a big machine?

**Users.**
- **Analysts:** dashboard and SQL over Gold.
- **Analytics engineers:** dbt models and tests.
- **Platform/finance:** query cost (bytes scanned).

**Why it matters (portfolio angle).** It demonstrates the core analytics-engineering loop used at companies like GitLab, Monzo and Shopify: ELT into columnar storage, modeling in dbt with tests and contracts, orchestration with lineage, and cost-aware serving. At 100M+ rows a laptop forces real engineering choices (out-of-core, partitioning, incrementality).

**Not in scope.**
- Real-time streaming (Kafka/Flink). The data is historical; simulated streaming would be theatre. It's mentioned as future work.
- ML (recommendations, propensity). That belongs to P2.
- Spark/EMR. It's unnecessary at this scale and would cost money; §4 explains why.
- Multi-user auth on the dashboard.

---

## 2. Data facts

**Source.** Kaggle "eCommerce behavior data from multi category store" (REES46 Marketing Platform), **2019-Oct and 2019-Nov only**, as plain uncompressed `.csv` (Oct 5.7 GB, Nov 9.0 GB; checked with `kaggle datasets files` on 2026-11-20). This corrects an earlier assumption of Oct 2019 – Apr 2020 as `.csv.gz`; that range belongs to the sibling cosmetics-shop dataset. We use the two months available, so weekly retention has about 8 weeks of follow-up (ADR 0011). Disk (D: 290 GB free) is not a constraint.

| Column | Raw type | Target type | Notes / quirks |
|---|---|---|---|
| `event_time` | string `YYYY-MM-DD HH:MM:SS UTC` | `TIMESTAMPTZ` (UTC) | literal ` UTC` suffix; parse with an explicit format, don't sniff |
| `event_type` | string | `VARCHAR` enum {view, cart, purchase} | the sibling "cosmetics" dataset also has `remove_from_cart`; assert accepted values and quarantine others |
| `product_id` | int | `BIGINT` | |
| `category_id` | int (up to ~19 digits) | `BIGINT` (or `HUGEINT`/`VARCHAR`; **measured: fits in int64**: every row in both months passed the BIGINT cast, 0 rejects) | |
| `category_code` | string, dotted taxonomy (`electronics.smartphone`) | `VARCHAR` nullable → split into `cat_l1..l3` | **measured NULL: 31.8% (Oct), 32.4% (Nov)**; keep the rows and bucket as `unknown` |
| `brand` | string | `VARCHAR` nullable, lower-cased | **measured NULL: 14.3% (Oct), 13.4% (Nov)** |
| `price` | float | `DECIMAL(12,2)` | measured: 0 or negative prices exist, 68,673 rows in Oct and 188,088 in Nov (0.16% and 0.28% of raw), the only quarantine reason → quarantine; extreme highs exist → flag, don't drop |
| `user_id` | int | `BIGINT` | |
| `user_session` | UUID string | `VARCHAR` | measured NULL: 2 rows (Oct) and about 10 (Nov) |

**Volumes (measured; compressed column is the uncompressed CSV, which is what Kaggle serves):**

| Month | CSV size | Raw rows | Exact duplicates removed in staging |
|---|---|---|---|
| 2019-Oct | 5.67 GB | 42,448,764 | 30,217 |
| 2019-Nov | 9.01 GB | 67,501,979 | 100,418 |
| 2019-Dec | not published for this store | n/a |

Two months total 109,950,743 raw rows (109,563,347 after dedup). The Bronze size against the CSV is in `benchmarks/report.md`. File sizes and sha256 are in `data/raw/MANIFEST.json`.

**Known quirks to test for:**
- Exact-duplicate rows.
- `cart` events with no prior `view` in the session.
- `purchase` with no `cart`. In this dataset purchases often appear without a cart event (measured: 33.1% of purchasing sessions over both months, but 53.7% in Oct against about 16% in Nov, ADR 0005), which breaks naïve strictly ordered funnels.
- Multiple purchases of the same product per session.
- A few users with enormous event counts (bots or scrapers).
- Price of the same `product_id` changing over time, which motivates the SCD2 snapshot.
- Timezone: the data is UTC, while the platform is Russia-based (UTC+3). For "day" semantics we keep UTC and document the choice; an `event_date_msk` column is optional.

---

## 3. SOTA / industry reference (what we borrow)

| Practice | Where it comes from | What we borrow |
|---|---|---|
| Medallion (Bronze/Silver/Gold) layering | Databricks lakehouse literature | the layer contract: Bronze = raw but typed-at-read, Silver = cleaned/conformed, Gold = business marts |
| ELT + dbt with tests, contracts, model versions | dbt Labs; widespread at modern data teams | contracts on marts, generic + singular tests, `state:modified+` slim CI |
| In-process OLAP on columnar files | DuckDB (Raasveldt & Mühleisen, SIGMOD 2019 demo); MotherDuck "big data is dead" argument | out-of-core hash aggregates/joins spilling to disk; Parquet pushdown |
| Software-defined assets + lineage | Dagster (`dagster-dbt` maps each dbt model to an asset and dbt tests to asset checks) | asset graph, monthly partitions, asset checks, sensors |
| Data observability | Monte Carlo / Elementary (dbt-native) | volume/freshness anomaly checks on key models (Elementary as a stretch) |
| Open table formats | Apache Iceberg / Delta / Hudi | **stretch only**: Iceberg on S3 via Athena, for schema evolution and time travel |
| Serverless query on the lake | Athena / Trino / BigQuery external tables | Glue-catalogued Parquet + partition projection; bytes-scanned governance |
| Sessionization | Google Analytics 30-min inactivity rule | rebuild sessions with `LAG` + gap > 30 min and compare against the provided `user_session` |
| Funnel analysis | Amplitude/Mixpanel funnel semantics (ordered vs unordered, conversion window) | define both "session-scoped any-order" and "strict ordered within 24 h"; report both |

**Why not Spark?** At about 180M rows / about 6 GB compressed, single-node DuckDB on 14 cores is typically faster than a small Spark cluster, with zero cluster overhead (published comparisons; magnitude **verify** with our own benchmark if time allows, by running PySpark local mode on one month as an optional baseline).

---

## 4. End-to-end architecture

```
                ┌──────────────────────────── Dagster (asset graph, monthly partitions) ─────────────────────────────┐
                │                                                                                                      │
 Kaggle ──► raw_files ──► bronze_events ──────► dbt: stg ──► int ──► marts ──► asset checks ──► gold_published (S3) │
 (.csv.gz)  (checksum     DuckDB streaming      (dagster-dbt; each model = asset, each test = check)      │           │
            manifest)     COPY→Parquet          │                                                           │           │
                          PARTITION_BY date     └─► snapshots (dim_products SCD2)                          │           │
                          + quarantine          │                                                           ▼           │
                                                └─► reconciliation checks           Glue tables (Terraform, │           │
                                                                                     partition projection)  │           │
                └──────────────────────── sensor: failed check → alert ─────────────────────────────────── ┼───────────┘
                                                                                                            ▼
          Local serving: DuckDB file (gold.duckdb) ──► Evidence.dev / Metabase        Athena workgroup (1 GB/query cap)
          Benchmarks: raw CSV vs Bronze vs Gold (DuckDB) vs Athena(S3 Gold)  ──► benchmarks/results/*.json ──► report.md
```

| Component | What | Why | How | Alternatives rejected (why) |
|---|---|---|---|---|
| Download | Kaggle CLI + sha256 manifest | reproducibility; skip work if already present | `kaggle datasets download -f <month>.csv.gz` | manual download (not reproducible) |
| Bronze ingest | DuckDB `read_csv` with explicit `columns=` → `COPY TO` Parquet, Hive partitions by `event_date`, zstd, ~128 MB row groups | streams with bounded memory; explicit schema avoids sniffing errors on 40M+ rows; daily partitions allow pruning | per-month run, overwrite only that month's partitions (write to temp dir, then atomic rename) | Pandas/Polars eager (OOM risk); Polars lazy streaming is viable but DuckDB is also the query engine, so one tool; Spark (overkill) |
| Quarantine | rows failing hard rules → `data/quarantine/` with `reject_reason` | no silent drops; auditable | `CASE` rules: unparseable time, invalid `event_type`, `price <= 0`, NULL `user_id`/`product_id` | dropping (hides data problems) |
| Dedup | in `stg` via `QUALIFY row_number() over (partition by all cols) = 1` | keep Bronze raw-faithful; dedup is a business rule | dbt staging | dedup in Bronze (loses audit trail) |
| Staging | types, lower-casing, category split, flags (`is_brand_missing`, `is_price_outlier`, `is_bot_user`) | flag, don't drop: analysts decide | dbt views (cheap) over Parquet | materialized tables (wasted disk) |
| Sessions | `int_sessions_rebuilt`: new session when gap > 30 min **or** `user_session` changes | provided `user_session` semantics are undocumented; rebuilding gives a defensible, comparable definition | `LAG(event_time) OVER (PARTITION BY user_id ORDER BY event_time)`; this is the heaviest query, materialized incrementally by date with a 1-day lookback | trusting `user_session` blindly; see §5 R3 |
| Marts | funnel (daily + session), abandonment, cohort retention (weekly cohorts across Oct–Dec), `dim_products` (SCD2 snapshot), `dim_users` | answer the §1 questions with stable contracts | incremental `delete+insert` by `event_date`; contracts enforced | one wide OBT (simpler, but no conformed dims to talk about) |
| Data quality | dbt generic tests, `dbt_expectations` (ranges, row-count-between), singular reconciliation tests, source freshness | contracts catch schema drift; reconciliation catches lost rows | `dbt build` runs tests after each model; Dagster turns them into asset checks | Great Expectations standalone (duplicates dbt; heavier) |
| Orchestration | **Dagster** (changed from Prefect) | `dagster-dbt` gives model-level lineage, dbt tests as asset checks, native monthly partitions + backfills, sensors for alerting; it's the asset-centric model data teams increasingly adopt | `Definitions` with `bronze_events` (MonthlyPartitionsDefinition) → `@dbt_assets` → `gold_published` | Prefect (good for generic task flows, but dbt runs as one opaque task with no per-model lineage); Airflow (heavy on Windows, needs Docker) |
| Local serving | `gold.duckdb` with Gold tables | dashboard needs a stable file; fast | dbt target `local`, `external` materializations or tables | — |
| Dashboard | **Evidence.dev** primary; Metabase optional | Evidence reads DuckDB natively and is code-reviewed (BI-as-code); Metabase's DuckDB driver is community-maintained (risk) | Evidence pages: Funnel, Abandonment, Retention, Data Quality | Superset (heavy), Streamlit (not BI) |
| Cloud publish | Gold Parquet → S3; Glue tables declared in Terraform with **partition projection** | no crawler cost; no `MSCK REPAIR`; Athena prunes partitions with zero metadata calls | `aws s3 sync` (or `boto3` with checksum compare), only Gold (+ optionally one Bronze month for the scan-cost demo) | Glue crawler (billed per DPU-hour, schema guesses); Athena CTAS from Bronze on S3 (costs scan on every rebuild) |
| Athena governance | workgroup with enforced settings, per-query data-scanned cutoff, results bucket with 1-day lifecycle | hard cap on cost mistakes | Terraform `aws_athena_workgroup` `bytes_scanned_cutoff_per_query` | trust the human (no) |
| IaC | Terraform, local state (gitignored) | reproducible create/destroy | `infra/terraform` | CDK (fine, but TF is more common in data teams); ClickOps (not reproducible) |
| CI | GitHub Actions: ruff, mypy, sqlfluff, pytest, `dbt build --target ci` on a 10k-row fixture | fast and free; no data download | fixture committed; DuckDB in-memory | full-data CI (impossible on free runners) |

**Stretch (Optional; only after the Session 2 core exit checks pass):** Iceberg Gold tables via Athena (`CREATE TABLE ... TBLPROPERTIES ('table_type'='ICEBERG')`), showing time travel and schema evolution; Elementary observability report; PySpark local baseline.

---

## 5. Red team — what can go wrong

| # | Assumption / risk | Likelihood | Impact | Detection signal | Mitigation | Fallback |
|---|---|---|---|---|---|---|
| R1 | DuckDB stays under 4 GB on the window-function sessionization over 180M rows | Med | High (spill, extreme slowness) | peak RSS log; temp dir growth; > 15 min runtime | process per `event_date` with a 1-day lookback; `ORDER BY` within partitions; `preserve_insertion_order=false`; temp dir on D: | raise limit to 8 GB (24 GB RAM allows it) and document; per-user-hash bucketing |
| R2 | Kaggle download is reliable and the license allows redistribution | Med | Med | checksum mismatch; license text | never redistribute data; fixtures are tiny samples (check the dataset's license: it says "free to use" (verify) and credit REES46) | document manual download steps |
| R3 | The provided `user_session` is a meaningful session | Med | High for funnel metrics | compare: sessions/user and events/session distributions, % of provided sessions spanning > 30-min gaps, % of rebuilt sessions with > 1 provided id | marts use **rebuilt sessions** as the canonical `session_key`; keep `user_session` for comparison; report the agreement rate in README | if they agree > 98% (verify), use provided ids and say so |
| R4 | Funnel is strictly view → cart → purchase | **High it's wrong** | High (nonsense conversion rates) | % of purchases with no cart in session; % with no view | define two funnels explicitly: (a) session reached step (any order); (b) strict ordered within 24 h; report both; never compute step rate where the numerator isn't a subset | — |
| R5 | Bots/outliers distort the funnel | Med | Med | users with > p99.9 events/day, > N views/minute | `is_bot_user` flag with a documented threshold; dashboards default to excluding them, with a toggle | — |
| R6 | Price is clean | Low that it's clean | Med (revenue) | price ≤ 0; z-score per product; price changes > 10× | quarantine ≤ 0; flag outliers; revenue uses purchase-event price | — |
| R7 | Incremental models are correct on reruns and late data | Med | High (double counting) | rerun-equality test fails | `delete+insert` per date partition; singular test: full-refresh counts == incremental counts on a fixture | full-refresh on small data |
| R8 | `dagster-dbt` + DuckDB + Windows works smoothly | Med | Med | install errors, file-lock errors (DuckDB is single-writer) | run dbt with `threads: 1` writer on the `.duckdb` file or use external Parquet materializations; run Dagster in WSL2 if Windows paths are flaky | Prefect or plain Makefile orchestration (ADR documents the switch) |
| R9 | Metabase DuckDB driver works | Med-High it breaks | Low | container won't load the driver | Evidence.dev is primary | screenshots from Evidence |
| R10 | Benchmarks are fair | **High they won't be** without care | High (credibility) | huge variance between runs; CSV "faster" than Parquet (cache artefact) | same `threads`, same machine state, run cold (new process + OS cache flush where possible: use a fresh file copy or report "warm only" honestly) and warm, N = 5, median + p95, record bytes read and peak RSS; publish the harness | report warm-only with the caveat |
| R11 | Athena costs stay cents | Low risk with guards | Med | Budgets alarm; workgroup metrics | 1 GB per-query cap; publish Gold only; projection prevents full scans; 1-day results lifecycle | `make aws-down` |
| R12 | Partition projection config matches S3 layout | Med | Med (0 rows returned silently) | Athena count ≠ DuckDB count | parity test in `make athena-bench`: per-mart row counts must match | explicit partitions via `ALTER TABLE ADD PARTITION` |
| R13 | `category_id` fits in BIGINT | Low-Med | High (silent overflow) | cast error or negative ids | read as `VARCHAR` in Bronze, cast in staging with a test | keep as `VARCHAR` |
| R14 | 3 months is "big data" enough to be impressive | — | Narrative | — | frame it as "laptop-scale lakehouse that is cost-optimal", and show a scale curve (1 → 2 → 3 months: runtime vs rows, near-linear?) | — |
| R15 | Retention with Oct-Dec only | — | Med | — | weekly cohorts give more points (about 13 weeks); state that Nov/Dec are holiday-seasonal (Black Friday), so retention is confounded | add Jan 2020 if time allows |
| R16 | "First event in window" = new user (**left-censoring**) | **High it's wrong** | High (early cohorts inflated with returning users) | cohort week 1 size ≫ later cohorts | label the cohort "first seen in window", treat the first 2 weeks of Oct as burn-in (excluded from cohort charts), and state the caveat on the dashboard | report only cohorts from week 3 onward |
| R17 | Athena per-query cost ≈ bytes × price | Med | Low | bill vs estimate mismatch | Athena bills a **10 MB minimum per query**, so tiny Gold queries cost the minimum; the cost model uses `max(bytes, 10 MB)` | — |

**Weaknesses in the original README plan, now fixed:**
- Prefect was replaced by Dagster for dbt lineage (README updated).
- 2 months → 3 months.
- The funnel definitions were ambiguous; they are now explicit.
- Sessionization was assumed; it is now compared.
- The "Pandas baseline" is kept but limited to one day, because a full month would just OOM.
- A crawler-free Glue catalogue was added.

---

## 6. Evaluation protocol

### Correctness metrics (must pass, not "nice to have")
- **Reconciliation:** for every month, `raw_rows = bronze_rows + quarantine_rows`, and `bronze_rows = stg_rows + duplicate_rows`. Exact equality.
- **Idempotency:** two consecutive ingests or `dbt build` runs → identical row counts per table and identical `sum(hash(*))` per partition.
- **Parity:** row counts and `sum(revenue)` per mart are identical in DuckDB local vs Athena.
- **Test pass rate:** 100% of dbt tests (warn-level tests allowed only for documented soft checks, such as outlier rates).

### Business metric definitions (frozen; changes need approval)
- **Session:** events of one `user_id` ordered by time; new session when gap > 30 min or the provided `user_session` changes.
- **Session funnel (any-order):** `view_sessions`, `cart_sessions`, `purchase_sessions` = sessions with ≥ 1 event of that type. `cart_rate = cart_sessions / view_sessions` (only over sessions with a view); `purchase_rate = purchase_sessions / cart_sessions` (only over sessions that have both).
- **Strict funnel:** `view → cart` within 24 h for the same `product_id`, `cart → purchase` within 24 h for the same `product_id`.
- **Cart abandonment rate:** carted (user, product) pairs with no purchase of that product by that user within 24 h ÷ all carted pairs; `abandoned_value = Σ price at cart time`.
- **Cohort retention (weekly):** cohort = ISO week of first event; `retention_k = users active in week cohort+k / cohort size`.
- **Revenue:** Σ price over purchase events (deduplicated).

### Performance metrics
For each query Q ∈ {daily funnel, top-20 abandoned categories, weekly retention} and layer L ∈ {raw CSV.gz, Bronze Parquet, Gold DuckDB, Athena on S3 Gold}, record:
- wall-time median and p95 over N = 5 runs, cold and warm;
- bytes read (DuckDB `EXPLAIN ANALYZE` / Athena `DataScannedInBytes`);
- peak RSS;
- Athena $ = bytes / 1 TB × $5 (check the region's price).

Also measure ingest throughput (rows/s, MB/s) and a scale curve over 1 → 3 months.

**Targets:** measure first. Expectation, as a hypothesis: Gold is ≥ 10× faster than raw CSV and scans ≥ 100× fewer bytes. If not, investigate before publishing.

**Avoiding self-deception.**
- Same thread count everywhere.
- Report cold runs honestly. Windows file cache can't easily be flushed, so either reboot or report "warm" clearly.
- Don't compare a Gold pre-aggregate against a raw full scan *without* saying the comparison includes modeling work. Report the Gold build time as an amortized cost.
- Run identical SQL semantics on each layer; verify by result equality.

---

## 7. Experiment plan (ordered)

1. **E1 Ingest memory.** Hypothesis: streaming `COPY` keeps RSS < 4 GB for Nov. Method: run with the limit and log RSS. Success: < 4 GB and < 10 min (verify).
2. **E2 Compression/row-group choice.** Hypothesis: zstd with ~128 MB row groups beats snappy on size, with similar scan time. Method: Nov, both configs. Success: size reduction with < 10% scan penalty; pick one and write the ADR.
3. **E3 Session comparison.** Hypothesis: rebuilt sessions agree with `user_session` in > 95% of events (verify). Method: agreement matrix between **pure gap-based** sessions (30-min rule only, ignoring `user_session`) and the provided ids. The canonical `session_key` (gap OR id change) can never be coarser than the provided id, so comparing against it would be circular. Success: a documented agreement rate; the choice is justified.
4. **E4 Funnel semantics.** Hypothesis: the strict funnel shows materially lower conversion than the any-order funnel. Method: compute both. Success: both on the dashboard with an explanation.
5. **E5 Layer benchmark.** As in §6. Success: a reproducible report.
6. **E6 Scale curve.** 1/2/3 months, ingest and transform times. Success: near-linear scaling, or the bottleneck identified.
7. **E7 Athena cost.** Gold vs (optional) one Bronze month, partition-pruned vs not. Success: the $ difference is shown, with total spend < $0.50.
8. **E8 (stretch) Iceberg.** Time-travel demo plus an `ALTER TABLE` schema evolution.

---

## 8. Operational concerns

- **Reproducibility.** `uv.lock`, pinned dbt packages, data checksums in the manifest, Terraform version pinned, every number regenerated by `make bench`.
- **Idempotency.** Partition-overwrite writes (temp dir + rename); dbt `delete+insert` by date; downloads keyed by checksum.
- **Observability.**
  - Ingest metrics are logged as JSON.
  - Dagster run history and asset-check results.
  - The dashboard has a data-quality page (quarantine counts by reason, NULL rates, bot share, freshness).
  - A sensor sends a webhook on a failed check.
- **Cost.**
  - S3 for about 3 GB of Gold+Bronze is ≈ $0.07/month.
  - Athena for about 50 queries × ≤ 200 MB is ≈ 10 GB ≈ $0.05.
  - Glue catalog is free tier (1M objects).
  - Total is **< $1** (≈ ₹80) if torn down within a month.
  - Budget alarm $5.
- **Security.**
  - Bucket: block public access, SSE-S3, bucket policy denies non-TLS access.
  - IAM user/role limited to that bucket, Glue DB and workgroup.
  - Kaggle/AWS credentials only in the user profile, never in the repo.
  - detect-secrets pre-commit.
- **Failure modes.**
  - Partial ingest: the temp dir isn't renamed, so it's safe to rerun.
  - Disk full: check free space before ingest (need ≥ 3× month size).
  - DuckDB file lock: single writer; Dagster runs serially for dbt.
- **Teardown.** `make aws-down` (empty the bucket and destroy); `make clean-data` (ask first).

---

## 9. Session plan (2 chats)

| Session | Goal (one sentence) | Core scope | Optional | Exit evidence |
|---|---|---|---|---|
| **1. Local lakehouse** | Every raw row is accounted for and modeled into tested Gold marts. | scaffold + CI, download, Bronze + quarantine, reconciliation, dbt staging/int/marts + tests + contracts, minimal Dagster | SCD2 snapshot, Elementary | idempotent reruns, 0 failed dbt tests, measured data facts in PROGRESS |
| **2. Prove, show, publish** | Show with numbers why the design is fast and cheap, and make it usable. | benchmarks, Evidence.dev dashboard (UI/UX skills), Terraform S3+Glue+Athena, parity, teardown, README/ADRs | Bronze Athena scan, scale curve, Spark, Iceberg | generated bench report, accessible dashboard, Athena parity, empty TF state, spend < $0.50 |

**Why split here.** Session 1 produces a *correct* dataset, and nothing in Session 2 is trustworthy without it. Session 2 is all about *evidence and presentation*, so benchmarks, UI and cloud are done together once the data is frozen. AWS sits at the end of a single session so resources live for hours, not weeks (cost).

**What we simplified for explainability.** We kept one storage format (Parquet) and one engine (DuckDB), and used Athena only as a mirror. Dagster is kept minimal (one asset plus the dbt assets) because its graph *is* the lineage diagram. SCD2, Elementary and Iceberg are optional.

## 10. Interview narrative

**Talking points:**
1. "I treated a laptop as a cost constraint, not an excuse. 180M+ rows, out-of-core, capped at 4 GB of RAM, and the reconciliation is exact to the row."
2. "Bronze is raw-faithful; dedup and flags live in staging. So every dropped or flagged row is explainable, and quarantine has reasons."
3. "I didn't trust the dataset's session id. I rebuilt sessions with the 30-minute rule and measured the agreement."
4. "I defined two funnels, because about X% of purchases have no cart event (measured). A strict funnel would be misleading."
5. "Dagster turns each dbt model into an asset and each test into a check, so lineage and failures are visible per model, not per job."
6. "On AWS I avoided crawlers and used partition projection plus a per-query scan cap. The whole cloud bill was under a dollar."
7. "My benchmarks report median and p95, cold and warm, with bytes scanned, and the harness is in the repo."

**Hard questions:**
- *"Why not Spark?"* At this size, single-node vectorized execution avoids shuffle and cluster overhead. I'd switch when data no longer fits on one node's disk, or when concurrency needs exceed one process. Then the same Parquet on S3 moves to Spark/Trino with no reformatting.
- *"Why not Iceberg from the start?"* I had a single writer and append-mostly data, so plain Hive-partitioned Parquet was enough. Iceberg earns its complexity with concurrent writers, schema evolution or time travel; I demo it as a stretch.
- *"How do you know the incremental model is correct?"* A test compares full-refresh vs incremental outputs on fixtures, and a rerun-equality check runs on full data.
- *"What happens with late-arriving events?"* Incremental models reprocess a 1-day lookback window. For later arrivals, the partition is re-materialized via a Dagster backfill.
- *"DuckDB is single-writer. How does this scale to a team?"* Serving moves to MotherDuck/Athena, or Gold goes to a shared catalog (Iceberg + Glue). Transform runs stay serialized by the orchestrator.
- *"Your dataset is from 2019. So what?"* The engineering is date-agnostic. What matters is volume, dirtiness and the cost model, all of which are real.

---

## 11. Decision log (ADRs to write in `docs/decisions/`)
- 0001 — DuckDB over Pandas/Polars/Spark for ingest and transform
- 0002 — Dagster over Prefect/Airflow (dbt asset lineage, partitions, checks)
- 0003 — Bronze stays raw-faithful; dedup in staging; quarantine with reasons
- 0004 — Session definition: rebuilt 30-min sessions vs provided `user_session` (with E3 evidence)
- 0005 — Two funnel definitions (any-order vs strict) and why
- 0006 — Parquet zstd + daily Hive partitions (E2 evidence)
- 0007 — Evidence.dev over Metabase (driver risk)
- 0008 — Glue tables via Terraform with partition projection; no crawlers
- 0009 — Athena workgroup scan cap and publish-Gold-only policy
- 0010 — (stretch) Iceberg adoption criteria
