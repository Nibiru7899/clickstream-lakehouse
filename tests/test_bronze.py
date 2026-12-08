from pathlib import Path

import duckdb
import pytest

from ingestion.bronze import ingest_month
from ingestion.config import Settings

FIXTURE = Path(__file__).parent / "fixtures" / "events_sample.csv.gz"


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(data_dir=tmp_path, duckdb_threads=2, duckdb_memory_limit="1GB")


def test_reconciliation_and_reasons(settings: Settings) -> None:
    rec = ingest_month(FIXTURE, "2019-Oct", settings)
    assert rec.rows_raw == rec.rows_bronze + rec.rows_quarantine
    assert rec.rows_quarantine == 5
    assert rec.quarantine_by_reason == {
        "invalid_event_type": 1,
        "non_positive_price": 2,
        "null_user_id": 1,
        "unparseable_event_time": 1,
    }
    n = (
        duckdb.connect()
        .execute(
            f"SELECT count(*) FROM read_parquet('{settings.bronze_dir.as_posix()}/*/*.parquet')"
        )
        .fetchone()
    )
    assert n is not None and n[0] == rec.rows_bronze


def test_idempotent_rerun(settings: Settings) -> None:
    a = ingest_month(FIXTURE, "2019-Oct", settings)
    b = ingest_month(FIXTURE, "2019-Oct", settings)
    assert (a.rows_raw, a.rows_bronze, a.rows_quarantine) == (
        b.rows_raw,
        b.rows_bronze,
        b.rows_quarantine,
    )
    assert a.partition_hashes == b.partition_hashes
    parts = list(settings.bronze_dir.glob("event_date=*"))
    assert len(parts) == len(a.partition_hashes)


def test_timestamps_are_utc_timestamptz(settings: Settings) -> None:
    ingest_month(FIXTURE, "2019-Oct", settings)
    glob = f"{settings.bronze_dir.as_posix()}/*/*.parquet"
    row = (
        duckdb.connect()
        .execute(f"SELECT typeof(event_time) FROM read_parquet('{glob}') LIMIT 1")
        .fetchone()
    )
    assert row is not None and row[0] == "TIMESTAMP WITH TIME ZONE"


HEADER = (
    "event_time,event_type,product_id,category_id,category_code,brand,price,user_id,user_session\n"
)


def _csv(path: Path, times: list[str]) -> Path:
    rows = [f"{t} UTC,view,1,2,electronics.phone,acme,9.99,{i},s{i}\n" for i, t in enumerate(times)]
    path.write_bytes((HEADER + "".join(rows)).encode())
    return path


def _day_count(settings: Settings, day: str) -> int:
    glob = f"{settings.bronze_dir.as_posix()}/event_date={day}/*.parquet"
    row = duckdb.connect().execute(f"SELECT count(*) FROM read_parquet('{glob}')").fetchone()
    return int(row[0]) if row else 0


def test_overlapping_batches_do_not_overwrite_each_other(
    settings: Settings, tmp_path: Path
) -> None:
    # Both exports contain events for 2019-10-31 (a late-arriving event in the November file).
    oct_csv = _csv(tmp_path / "oct.csv", ["2019-10-30 10:00:00", "2019-10-31 23:00:00"])
    nov_csv = _csv(tmp_path / "nov.csv", ["2019-10-31 23:59:00", "2019-11-01 00:10:00"])
    ingest_month(oct_csv, "2019-Oct", settings)
    ingest_month(nov_csv, "2019-Nov", settings)
    assert _day_count(settings, "2019-10-31") == 2
    # Re-running one batch replaces only its own rows on the shared day.
    ingest_month(oct_csv, "2019-Oct", settings)
    assert _day_count(settings, "2019-10-31") == 2
    assert _day_count(settings, "2019-10-30") == 1
    assert _day_count(settings, "2019-11-01") == 1


def test_rerun_with_fewer_days_removes_stale_days(settings: Settings, tmp_path: Path) -> None:
    ingest_month(
        _csv(tmp_path / "a.csv", ["2019-10-01 01:00:00", "2019-10-02 01:00:00"]), "b1", settings
    )
    ingest_month(_csv(tmp_path / "b.csv", ["2019-10-01 02:00:00"]), "b1", settings)
    assert _day_count(settings, "2019-10-01") == 1
    assert not (settings.bronze_dir / "event_date=2019-10-02").exists()


def test_batch_id_is_validated(settings: Settings, tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        ingest_month(_csv(tmp_path / "c.csv", ["2019-10-01 01:00:00"]), "../evil", settings)
