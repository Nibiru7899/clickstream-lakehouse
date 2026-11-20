# AGENTS.md — 01-clickstream-lakehouse

Operating manual for AI coding agents and humans working in this repo.

## 0. Start here (read first in every new chat)

This folder is **self-contained**. A new chat needs nothing outside it.

**How to run a session.** Open a chat with this folder as the working directory and say:
> "Read `AGENTS.md` fully and `docs/PROGRESS.md`. Then read only the `CONTEXT.md` sections listed for Session N. Do **Session N only**, finish its exit checklist, and update `docs/PROGRESS.md`."

**Sessions:** **2 sessions.** Session 1: Local lakehouse. Session 2: Prove it, show it, publish it. One session = one chat, finished completely: every exit-checklist box ticked, with command output shown. If a session can't finish, write exactly where it stopped in `docs/PROGRESS.md` instead of leaving half-done work unexplained.

**Machine:** Windows 11 · i7-13650HX (14C/20T) · 24 GB RAM · RTX 4060 Laptop **8 GB VRAM** (Windows reports 4 GB; `nvidia-smi` shows 8 GB) · D: ~290 GB free (all data goes on D:) · Python 3.12 · Docker Desktop (WSL2) · Git · AWS CLI v2 · Ollama (`qwen2.5-coder:7b`)

One-time machine setup. Skip any line that's already done; each is safe to re-run:
- `winget install --id=astral-sh.uv -e` installs `uv` (Python and dependency manager).
- `winget install --id=ezwinports.make -e` installs `make`, so every repo uses the same `make` targets.
- `C:\Users\<you>\.wslconfig` caps Docker/WSL2 at `memory=10GB` and `processors=8`, so Docker can't starve the laptop.
- AWS, before any cloud step:
  1. Choose the **Free plan** when creating the account. On it, AWS can only spend your credits and can't bill your card until you upgrade (verify current terms on the signup page).
  2. Turn on MFA for root, then never use root again.
  3. Create an IAM user and run `aws configure --profile capstone`. Use region `ap-south-1`.
  4. Create a **$5 budget alarm** (Billing → Budgets) before anything else.

**Cost:** **≤ $0.50 total** (S3 ≈ a few GB, Athena ≈ cents with a 1 GB per-query cap). Only Session 2 touches AWS, and it ends with `make aws-down`. **₹0 mode:** skip the AWS block in Session 2; everything else is still a complete project. **Your account has ~$140 in AWS credits** (Free plan), which covers this many times over. Credits **expire** (Free plan ≈ 6 months after account creation; check Billing → Credits for the exact date), so do this project's AWS session before then. Credits don't make carelessness free: teardown still happens the same day.

**Paid-service traps (never use without asking):** dbt Cloud, Dagster+, Evidence Cloud, MotherDuck, Metabase Cloud, Glue crawlers, Athena without a scan cap, S3 versioning on the data bucket. Use only the free, open-source, self-hosted versions listed in CONTEXT.md.

**Keep it simple.** Every task is marked **Core** or **Optional**. Do Optional items only after all Core exit checks pass. If a Core item turns out much harder than planned, choose the simpler option and record why (ADR + PROGRESS).

**Explainability.** Each session ends by updating:
- the README section **"How it works, in plain English"**, so a non-expert can follow it;
- the "Explain it in 5 sentences" box in `docs/PROGRESS.md`;
- the "what broke" log.

Every metric in the README is defined in one plain sentence.

**UI/UX rules for this project.** Whenever a session builds or changes a screen:
1. Invoke the **`impeccable`** skill *before* writing UI code. Use it for the design direction and again for a polish/audit pass when the screen works.
2. Invoke **`dataviz`** before making any chart.
3. Invoke **`design:ux-copy`** for labels, button text, empty states and error messages.
4. Invoke **`design:accessibility-review`** before the session's exit checklist.

House rules:
- One primary action per screen.
- Every data view has loading, empty and error states.
- Every metric has a plain-language tooltip ("Calibration error: how far predicted % is from what really happened").
- Numbers are formatted (thousands separators, units, ₹/$/IDR).
- Use a colour-blind-safe palette.
- Nothing on screen needs the README to be understood.

**End of every session:**
1. Run `make test`.
2. Update `docs/PROGRESS.md`.
3. Ask the human before committing, then commit with Conventional Commits.
4. Write the exact first step of the next session in PROGRESS.

---

## 1. Mission
Build an out-of-core, tested, idempotent lakehouse over the REES46 clickstream (Oct–Nov 2019):
raw `.csv.gz` → Bronze Parquet → dbt Silver/Gold → local DuckDB + AWS Athena → dashboard, with fair benchmarks.
**[CONTEXT.md](CONTEXT.md) is the source of truth** for design, metrics and rationale. If this file and CONTEXT.md disagree, CONTEXT.md wins; fix this file.

## 2. Commands (all *planned*: none exist yet. Create them in Session 1)
| Command | Does | Expected evidence |
|---|---|---|
| `make setup` | `uv sync`, pre-commit install, `dbt deps` | exits 0, `.venv/` exists |
| `make data MONTHS="2019-Oct 2019-Nov"` | Kaggle download to `data/raw/`, sha256 recorded in `data/raw/MANIFEST.json` | files and checksums present |
| `make ingest MONTH=2019-Oct` | Dagster partition run: raw → Bronze Parquet + quarantine | reconciliation log line `raw = bronze + quarantine` (dupes are removed later in staging: `bronze = stg + dupes`) |
| `make transform` | `dbt build` (run + test + snapshot) | `dbt build` summary, 0 errors |
| `make test` | ruff, mypy, pytest, `dbt build --target ci` on fixtures | all green in < 3 min |
| `make bench` | runs `benchmarks/` suite, writes `benchmarks/results/*.json` and `report.md` | report table regenerated |
| `make run` | `dagster dev` + dashboard container | UI at localhost:3000 |
| `make aws-plan` / `make aws-up` | `terraform plan` / `apply` in `infra/terraform` | plan output; **ask a human before apply** |
| `make publish` | sync Gold Parquet to S3, refresh Glue partitions (projection, no crawler) | `aws s3 ls` listing |
| `make athena-bench` | runs Athena queries, records bytes scanned and cost | JSON with `DataScannedInBytes` |
| `make aws-down` | `terraform destroy` + empty bucket | `terraform state list` is empty |
| `make lint-sql` | `sqlfluff lint dbt/models` | 0 violations |

## 3. Repo map
| Path | Purpose | May contain | Must NOT contain |
|---|---|---|---|
| `data/raw/` | Kaggle downloads | `.csv.gz`, `MANIFEST.json` | anything committed (gitignored) |
| `data/bronze/` | Hive-partitioned Parquet `event_date=YYYY-MM-DD/` | Parquet only | hand-edited files |
| `data/quarantine/` | rejected rows plus `reject_reason` | Parquet | silently dropped data |
| `ingestion/` | Python + DuckDB ingest code (pure functions, testable) | `.py` | dbt SQL |
| `orchestration/` | Dagster definitions: assets, partitions, schedules, sensors | `.py` | business logic (keep it in ingestion/ or dbt) |
| `dbt/` | dbt project (`staging/`, `intermediate/`, `marts/`, `snapshots/`, `tests/`) | SQL, YAML | Python models unless justified in an ADR |
| `benchmarks/` | query suite, harness, results, report | SQL, `.py`, JSON | numbers typed in by hand |
| `infra/terraform/` | S3, Glue DB/tables, Athena workgroup, IAM, budget | `.tf` | state files, `.tfvars` with secrets |
| `dashboards/` | Evidence.dev/Metabase definitions, screenshots | md/SQL/png | credentials |
| `tests/` | pytest plus `tests/fixtures/` (≤ 10k-row sample, committed) | small fixtures | full-month data |
| `docs/decisions/` | ADRs `NNNN-title.md` | md | — |

## 4. Hard invariants (NEVER)
- **Never load a full month into Pandas.** That is exactly the failure this project exists to avoid. Use DuckDB/Arrow streaming.
- **Never drop rows silently.** Every rejected row goes to quarantine with a reason, so that reconciliation holds exactly.
- **Never use non-idempotent writes.** Re-running a partition must yield identical row counts and checksums; a backfill must be safe.
- **Never commit data, `.env`, `kaggle.json`, `*.tfstate`.** Leaks are irreversible.
- **Never run `terraform apply` or `destroy`, create AWS resources, or run Athena on raw/Bronze without a human OK.** These cost money and change shared state.
- **Never run Glue crawlers.** They're billed per DPU-hour and unnecessary; we declare the schema in Terraform and use partition projection.
- **Never hand-edit benchmark numbers or claim numbers you didn't produce.** Every figure in README must come from `benchmarks/results/*.json`.
- **Never redefine a metric** (session, funnel step, retention) without updating CONTEXT.md §6 and getting human approval. Changing a definition invalidates comparisons.
- **Never use `SELECT *` in marts.** Explicit columns are part of the contract.
- **Never store timestamps without a timezone.** The source is UTC; everything stays `TIMESTAMPTZ` in UTC until presentation.

## 5. Conventions
- **Python 3.12, uv** (`uv add`, commit `uv.lock`). Format and lint with ruff (line length 100). mypy `--strict` on `ingestion/` and `orchestration/`, lenient on scripts.
- **pytest:** unit tests for ingest functions and integration tests on fixtures; mark slow ones `@pytest.mark.slow`, excluded from CI.
- **Pydantic v2** for configs (`Settings` from env) and for the ingest manifest/reconciliation records.
- **Logging:** structured JSON via `structlog` (or stdlib with a JSON formatter). Each ingest logs `month, rows_raw, rows_bronze, rows_quarantine, rows_dup, seconds, peak_rss_mb`.
- **DuckDB:** always `SET memory_limit='4GB'; SET threads=8; SET temp_directory='D:/.../data/tmp'`, from config.
- **dbt naming:** `stg_<source>__<entity>`, `int_<entity>_<verb>`, `fct_<process>`, `dim_<entity>`. One model per file. Each model has YAML with description, contract (marts), and tests.
- **SQL style:** sqlfluff (dialect `duckdb`, templater `dbt`), lowercase keywords, trailing commas, CTE-per-step, no implicit joins.
- **Commits:** Conventional Commits (`feat(ingest): ...`, `fix(dbt): ...`, `bench: ...`). One logical change per commit.

## 6. Session plan (each session = one chat, finished fully)

### Session 1: Local lakehouse (raw CSV → tested Gold marts)
**Read:** CONTEXT §1, §2, §4, §5 (R1, R3–R8, R13, R16), §6 (correctness + business definitions).
**Core**
- [ ] Scaffold: `pyproject.toml` (uv), Makefile, pre-commit (ruff, sqlfluff, detect-secrets), CI (`ruff`, `mypy`, `pytest`, `dbt build --target ci`), `docs/PROGRESS.md`.
- [ ] Fixture: `tests/fixtures/events_sample.csv.gz` with 10k rows, including NULL brand/category, a null session, a duplicate and a price ≤ 0.
- [ ] `make data`: Kaggle download of Oct and Nov 2019 (the only months published) with sha256 in `data/raw/MANIFEST.json`. Skips files already present. Kaggle token in `~/.kaggle/` (ask the human).
- [ ] `make ingest MONTH=…`: DuckDB streaming read with an explicit schema → Bronze Parquet partitioned by `event_date` (zstd), plus a quarantine table with `reject_reason`. Overwrites only that month (temp dir + rename).
- [ ] Reconciliation logged and tested: `raw = bronze + quarantine`, and later `bronze = stg + dupes`.
- [ ] dbt models:
  - `stg_rees46__events` (types, dedup, flags incl. `is_bot_user`)
  - `int_sessions_rebuilt` (30-min rule)
  - marts `fct_funnel_daily`, `fct_session_funnel` (any-order + strict), `fct_cart_abandonment`, `fct_cohort_retention_weekly` (burn-in weeks excluded), `dim_products`, `dim_users`
  - incremental `delete+insert` by date
- [ ] dbt tests (generic, `dbt_expectations`, singular reconciliation) and contracts on marts.
- [ ] Dagster, minimal: one monthly-partitioned `bronze_events` asset plus `@dbt_assets`. `make run` opens the asset graph (it doubles as the lineage picture for the README).
- [ ] E3 (session agreement) and E4 (two funnels) numbers written to PROGRESS.

**Optional:** `dim_products` as an SCD2 snapshot; Elementary report; `event_date_msk`.

**Exit checklist (show output)**
- [ ] `make ingest MONTH=2019-Oct` run twice gives identical counts and partition hashes; peak RSS logged.
- [ ] `make transform` gives 0 errors and 0 failed tests; a second run gives identical mart row counts.
- [ ] `make test` is green locally; CI is green after push (ask before pushing).
- [ ] PROGRESS: row counts per month, NULL rates, quarantine counts by reason, session agreement %, both funnel rates. All "(verify)" items in CONTEXT §2 are replaced with measured values.

### Session 2: Prove it, show it, publish it (benchmarks → dashboard → AWS → story)
**Read:** CONTEXT §4 (dashboard, cloud rows), §5 (R9–R12, R17), §6 (performance), §7 (E5–E7), §8, §10, §11.
**Core**
- [ ] Benchmark harness: 3 queries × layers (raw CSV.gz, Bronze, Gold), cold + warm, N = 5, median/p95, bytes read, peak RSS, fixed threads → `benchmarks/results/*.json` → generated `benchmarks/report.md`.
- [ ] **Dashboard (Evidence.dev)**. Follow the §0 UI rules: `impeccable` first, `dataviz` for charts, `ux-copy`, accessibility review.
  - Pages: Overview (KPIs + plain-English summary), Funnel (toggle any-order/strict, explained), Cart abandonment, Retention (cohort heatmap with the burn-in caveat), Data quality (quarantine, NULL rates, bot share, freshness).
- [ ] **AWS (ask the human before `apply`):**
  - Terraform: S3 (block public, SSE, lifecycle), Glue tables with partition projection (no crawlers), Athena workgroup (1 GB cap, results expire after 1 day), least-privilege IAM.
  - `make publish` (Gold only) → `make athena-bench`, then a parity test (counts and revenue equal DuckDB) → **`make aws-down`** the same day.
- [ ] README: results table generated from JSON, dashboard screenshots, plain-English section, the cost actually spent, "what broke".
- [ ] ADRs 0001–0009 (short: context, decision, consequence).

**Optional:** Athena scan of one Bronze month for the cost contrast; scale curve 1→3 months; PySpark local baseline; Iceberg demo.

**Exit checklist**
- [ ] `make bench` regenerates the report with no manual edits.
- [ ] Dashboard runs via `make run` and passes the accessibility review.
- [ ] Athena parity passes; `terraform state list` is empty after `make aws-down`; the spend shown in Billing is recorded.
- [ ] Fresh clone → `make setup test` is green. The README "Done when" boxes are all ticked.

## 7. Token and compute economy (for agents)
- Never `cat`/`Read` anything in `data/`. Inspect with DuckDB: `DESCRIBE`, `SUMMARIZE`, `SELECT ... LIMIT 20`, `count(*)`.
- Develop against `tests/fixtures/` first. Touch full months only to verify a finished step.
- Read CONTEXT.md by section (grep the heading) instead of the whole file each turn.
- Long jobs (full-month ingest, `dbt build` on full data, benchmarks) run in the background with logs written to `data/logs/`. Read only the tail or summary lines.
- Cap DuckDB memory at 4 GB and threads at 8, so the laptop stays usable and results stay comparable.
- Prefer `dbt build --select state:modified+` over full builds while iterating.
- Don't paste large outputs back into context; summarize counts and errors.

## 8. Verification protocol ("done" means)
A task is done only when:
1. the stated verification command was run, and its relevant output (exit code, counts, test summary) is shown;
2. tests covering the change exist and pass;
3. reconciliation and idempotency still hold;
4. any number added to docs comes from a results file.

Untested work is reported as "implemented, not verified", never as "done".

## 9. Stop and ask the human when
- an action creates, changes or destroys AWS resources, or could cost > $0.10;
- credentials or tokens are needed (Kaggle, AWS);
- deleting data outside `data/tmp/`, or re-downloading > 3 GB;
- changing metric definitions, session rules or quarantine rules;
- adding a heavy dependency or service (Spark, Iceberg catalog, Postgres) not in CONTEXT.md;
- results contradict CONTEXT.md expectations by > 2× (it may be a bug, not a discovery).

## 10. Subagents and harness guidance
- **Safe to parallelize** (read-only, or disjoint files): writing dbt model YAML docs/tests for different marts; writing benchmark SQL; drafting ADRs; Terraform module review; researching tool versions.
- **Single writer only:** `ingestion/` + `orchestration/` (shared asset graph), `dbt_project.yml` / `packages.yml`, Makefile, `infra/terraform/` state, anything under `data/`.
- **Never run two full-month jobs concurrently.** They contend for RAM and disk and invalidate benchmark timings.
- A supervising agent reviews each phase against §6 before the next phase begins; reviewers check claims against command output, not prose.
