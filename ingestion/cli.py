"""Command line entry: `python -m ingestion.cli ingest --month 2019-Oct`."""

import argparse
import hashlib
import json
import logging
import subprocess
import sys
import zipfile
from pathlib import Path

import structlog

from ingestion.bronze import find_raw, ingest_month
from ingestion.config import Settings


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(8 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


DATASET = "mkechinov/ecommerce-behavior-data-from-multi-category-store"


def download_months(settings: Settings, months: list[str]) -> None:
    """Kaggle download + unzip. Skips months already present."""
    settings.raw_dir.mkdir(parents=True, exist_ok=True)
    for month in months:
        csv = settings.raw_dir / f"{month}.csv"
        if csv.exists() or (settings.raw_dir / f"{month}.csv.gz").exists():
            continue
        zipped = settings.raw_dir / f"{month}.csv.zip"
        partial = settings.raw_dir / f"{month}.csv.zip.kaggle-partial"
        if not zipped.exists() or partial.exists():
            # No --quiet: it once stalled silently at 0 bytes. Progress output is the evidence.
            subprocess.run(
                ["kaggle", "datasets", "download", DATASET, "-f", f"{month}.csv",
                 "-p", str(settings.raw_dir)],
                check=True,
            )  # fmt: skip
        if zipped.exists():
            with zipfile.ZipFile(zipped) as z:
                z.extractall(settings.raw_dir)
            zipped.unlink()


def write_manifest(settings: Settings) -> Path:
    manifest = settings.raw_dir / "MANIFEST.json"
    known: dict[str, dict[str, object]] = (
        json.loads(manifest.read_text()) if manifest.exists() else {}
    )
    for p in sorted(settings.raw_dir.glob("*.csv*")):
        if p.name not in known or known[p.name]["bytes"] != p.stat().st_size:
            known[p.name] = {"bytes": p.stat().st_size, "sha256": _sha256(p)}
    manifest.write_text(json.dumps(known, indent=2))
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="ingestion")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_ing = sub.add_parser("ingest")
    p_ing.add_argument("--month", required=True)
    p_ing.add_argument("--file", type=Path, default=None)
    p_ing.add_argument("--data-dir", type=Path, default=None)
    sub.add_parser("manifest")
    p_data = sub.add_parser("data")
    p_data.add_argument("--months", nargs="+", required=True)
    args = parser.parse_args(argv)

    structlog.configure(
        processors=[
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(logging.INFO),
    )
    settings = Settings()
    if args.cmd == "ingest" and args.data_dir is not None:
        settings = Settings(data_dir=args.data_dir)
    if args.cmd == "manifest":
        print(write_manifest(settings))
        return 0
    if args.cmd == "data":
        download_months(settings, args.months)
        print(write_manifest(settings))
        return 0
    path = args.file or find_raw(settings, args.month)
    rec = ingest_month(path, args.month, settings)
    print(json.dumps(rec.model_dump(), default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
