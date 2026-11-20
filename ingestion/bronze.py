"""Raw CSV -> Bronze Parquet (+ quarantine). Streaming via DuckDB, never Pandas.

Every row is classified once. Rows with a hard-rule violation go to quarantine with a
`reject_reason`; the rest go to Bronze, typed, partitioned by `event_date` (UTC).
Re-running a month replaces only that month's partitions.
"""

import json
import shutil
import time
from pathlib import Path

import duckdb
import psutil
import structlog

from ingestion.config import Reconciliation, Settings

log = structlog.get_logger()

RAW_COLUMNS = {
    "event_time": "VARCHAR",
    "event_type": "VARCHAR",
    "product_id": "VARCHAR",
    "category_id": "VARCHAR",
    "category_code": "VARCHAR",
    "brand": "VARCHAR",
    "price": "VARCHAR",
    "user_id": "VARCHAR",
    "user_session": "VARCHAR",
}

# Hard rules, first match wins. Keep in sync with CONTEXT.md section 4 (Quarantine).
CLASSIFY_SQL = """
SELECT
    *,
    try_strptime(replace(event_time, ' UTC', ''), '%Y-%m-%d %H:%M:%S') AS _ts,
    CASE
        WHEN try_strptime(replace(event_time, ' UTC', ''), '%Y-%m-%d %H:%M:%S') IS NULL
            THEN 'unparseable_event_time'
        WHEN event_type IS NULL OR event_type NOT IN ('view', 'cart', 'purchase')
            THEN 'invalid_event_type'
        WHEN try_cast(user_id AS BIGINT) IS NULL THEN 'null_user_id'
        WHEN try_cast(product_id AS BIGINT) IS NULL THEN 'null_product_id'
        WHEN try_cast(category_id AS BIGINT) IS NULL THEN 'invalid_category_id'
        WHEN try_cast(price AS DECIMAL(12, 2)) IS NULL THEN 'invalid_price'
        WHEN try_cast(price AS DECIMAL(12, 2)) <= 0 THEN 'non_positive_price'
    END AS reject_reason
FROM raw
"""

BRONZE_SELECT = """
SELECT
    _ts AT TIME ZONE 'UTC' AS event_time,
    event_type,
    CAST(product_id AS BIGINT) AS product_id,
    CAST(category_id AS BIGINT) AS category_id,
    category_code,
    brand,
    CAST(price AS DECIMAL(12, 2)) AS price,
    CAST(user_id AS BIGINT) AS user_id,
    user_session,
    CAST(_ts AS DATE) AS event_date
FROM read_parquet('{classified}')
WHERE reject_reason IS NULL
"""

HASH_SQL = """
SELECT
    event_date::VARCHAR AS d,
    sum(hash(event_time, event_type, product_id, category_id, category_code, brand,
             price, user_id, user_session)::HUGEINT)::VARCHAR AS h
FROM read_parquet('{glob}', hive_partitioning = true)
GROUP BY 1
ORDER BY 1
"""


def connect(settings: Settings) -> duckdb.DuckDBPyConnection:
    settings.tmp_dir.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    con.execute(f"SET memory_limit='{settings.duckdb_memory_limit}'")
    con.execute(f"SET threads={settings.duckdb_threads}")
    con.execute(f"SET temp_directory='{settings.tmp_dir.as_posix()}'")
    return con


def peak_rss_mb() -> float:
    mem = psutil.Process().memory_info()
    return float(getattr(mem, "peak_wset", mem.rss)) / 1024 / 1024


def find_raw(settings: Settings, month: str) -> Path:
    for suffix in (".csv.gz", ".csv"):
        p = settings.raw_dir / f"{month}{suffix}"
        if p.exists():
            return p
    raise FileNotFoundError(f"no raw file for {month} in {settings.raw_dir}")


def ingest_month(csv_path: Path, month: str, settings: Settings) -> Reconciliation:
    started = time.perf_counter()
    work = settings.tmp_dir / f"ingest_{month}"
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    classified = work / "classified.parquet"
    new_bronze = work / "bronze"
    quarantine_tmp = work / "quarantine.parquet"

    con = connect(settings)
    cols = ", ".join(f"'{k}': '{v}'" for k, v in RAW_COLUMNS.items())
    con.execute(
        f"CREATE VIEW raw AS SELECT * FROM read_csv('{csv_path.as_posix()}', header = true, "
        f"columns = {{{cols}}}, nullstr = '', quote = '\"', escape = '\"')"
    )
    # One pass over the CSV. Everything else reads this intermediate Parquet.
    con.execute(
        f"COPY ({CLASSIFY_SQL}) TO '{classified.as_posix()}' (FORMAT parquet, COMPRESSION zstd)"
    )
    con.execute(
        f"COPY ({BRONZE_SELECT.format(classified=classified.as_posix())}) "
        f"TO '{new_bronze.as_posix()}' (FORMAT parquet, COMPRESSION zstd, "
        "PARTITION_BY (event_date), ROW_GROUP_SIZE 1000000)"
    )
    con.execute(
        "COPY (SELECT event_time, event_type, product_id, category_id, category_code, brand, "
        f"price, user_id, user_session, reject_reason FROM read_parquet('{classified.as_posix()}') "
        f"WHERE reject_reason IS NOT NULL) TO '{quarantine_tmp.as_posix()}' "
        "(FORMAT parquet, COMPRESSION zstd)"
    )

    row = con.execute(
        f"SELECT count(*), count(*) FILTER (WHERE reject_reason IS NULL) "
        f"FROM read_parquet('{classified.as_posix()}')"
    ).fetchone()
    assert row is not None
    rows_raw, rows_bronze = int(row[0]), int(row[1])
    by_reason = {
        str(r): int(c)
        for r, c in con.execute(
            f"SELECT reject_reason, count(*) FROM read_parquet('{classified.as_posix()}') "
            "WHERE reject_reason IS NOT NULL GROUP BY 1 ORDER BY 1"
        ).fetchall()
    }
    hashes = {
        str(d): str(h)
        for d, h in con.execute(
            HASH_SQL.format(glob=(new_bronze / "*" / "*.parquet").as_posix())
        ).fetchall()
    }
    con.close()

    _swap_in(settings, month, new_bronze, quarantine_tmp, sorted(hashes))
    shutil.rmtree(work, ignore_errors=True)

    rec = Reconciliation(
        month=month,
        rows_raw=rows_raw,
        rows_bronze=rows_bronze,
        rows_quarantine=sum(by_reason.values()),
        quarantine_by_reason=by_reason,
        partition_hashes=hashes,
        seconds=round(time.perf_counter() - started, 2),
        peak_rss_mb=round(peak_rss_mb(), 1),
    )
    if not rec.balanced:
        raise RuntimeError(f"reconciliation failed: {rec.model_dump(exclude={'partition_hashes'})}")
    log.info(
        "ingest_done",
        month=month,
        rows_raw=rec.rows_raw,
        rows_bronze=rec.rows_bronze,
        rows_quarantine=rec.rows_quarantine,
        rows_dup="computed_in_staging",
        seconds=rec.seconds,
        peak_rss_mb=rec.peak_rss_mb,
    )
    return rec


def _swap_in(
    settings: Settings, month: str, new_bronze: Path, quarantine_tmp: Path, dates: list[str]
) -> None:
    """Replace only this month's partitions: drop the ones it wrote last time, then move in."""
    settings.bronze_dir.mkdir(parents=True, exist_ok=True)
    settings.quarantine_dir.mkdir(parents=True, exist_ok=True)
    manifest = settings.bronze_dir / f"_manifest_{month}.json"
    if manifest.exists():
        for d in json.loads(manifest.read_text()):
            shutil.rmtree(settings.bronze_dir / f"event_date={d}", ignore_errors=True)
    for d in dates:
        target = settings.bronze_dir / f"event_date={d}"
        shutil.rmtree(target, ignore_errors=True)
        shutil.move(str(new_bronze / f"event_date={d}"), str(target))
    manifest.write_text(json.dumps(dates))
    q_target = settings.quarantine_dir / f"{month}.parquet"
    q_target.unlink(missing_ok=True)
    shutil.move(str(quarantine_tmp), str(q_target))
