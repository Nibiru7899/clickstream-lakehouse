import json
from pathlib import Path

from ingestion.cli import download_months, write_manifest
from ingestion.config import Settings


def test_manifest_records_size_and_sha256(tmp_path: Path) -> None:
    s = Settings(data_dir=tmp_path)
    s.raw_dir.mkdir(parents=True)
    (s.raw_dir / "2019-Oct.csv").write_bytes(b"a,b\n1,2\n")
    manifest = json.loads(write_manifest(s).read_text())
    entry = manifest["2019-Oct.csv"]
    assert entry["bytes"] == 8
    assert len(entry["sha256"]) == 64


def test_manifest_keeps_hash_when_file_unchanged(tmp_path: Path) -> None:
    s = Settings(data_dir=tmp_path)
    s.raw_dir.mkdir(parents=True)
    (s.raw_dir / "2019-Oct.csv").write_text("a,b\n1,2\n")
    first = json.loads(write_manifest(s).read_text())
    second = json.loads(write_manifest(s).read_text())
    assert first == second


def test_download_skips_months_already_present(tmp_path: Path) -> None:
    s = Settings(data_dir=tmp_path)
    s.raw_dir.mkdir(parents=True)
    (s.raw_dir / "2019-Oct.csv").write_text("x")
    # Would raise (no kaggle call is made) if the present month were not skipped.
    download_months(s, ["2019-Oct"])
