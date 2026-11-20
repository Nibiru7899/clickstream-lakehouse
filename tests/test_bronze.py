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
