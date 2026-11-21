"""Benchmark harness: 3 queries x 3 layers, N runs each, one fresh process per run.

Writes benchmarks/results/<query>__<layer>.json and regenerates benchmarks/report.md.
Run: make bench   (or: uv run python -m benchmarks.run --fixture  for a quick smoke run)
"""

import argparse
import json
import math
import statistics
import subprocess
import sys
from pathlib import Path

from benchmarks.queries import LAYERS, QUERIES
from benchmarks.report import write_report
from ingestion.config import REPO_ROOT, Settings

RESULTS = Path(__file__).parent / "results"


def size_mb(path: Path, pattern: str | None = None) -> float:
    if pattern is not None:
        files = [p for p in path.glob(pattern) if p.is_file()]
    elif path.is_file():
        files = [path]
    else:
        files = [p for p in path.rglob("*") if p.is_file()]
    return round(sum(f.stat().st_size for f in files) / 1024 / 1024, 1)


def p95(values: list[float]) -> float:
    s = sorted(values)
    return s[max(0, math.ceil(0.95 * len(s)) - 1)]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=5)
    ap.add_argument("--fixture", action="store_true", help="use the CI fixture layers")
    ap.add_argument("--raw", type=Path, default=None, help="one raw CSV(.gz) instead of all months")
    args = ap.parse_args()

    s = Settings()
    if args.fixture:
        raw = REPO_ROOT / "tests/fixtures/events_sample.csv.gz"
        bronze = REPO_ROOT / "data/tmp/ci/bronze"
        gold = REPO_ROOT / "data/tmp/ci.duckdb"
        out = RESULTS / "fixture"
    else:
        raw = args.raw or s.raw_dir / "2019-*.csv"  # all months, same data as Bronze and Gold
        bronze = s.bronze_dir
        gold = s.data_dir / "gold.duckdb"
        out = RESULTS
    paths = {
        "raw": raw.as_posix(),
        "spill": (s.tmp_dir / "bench_spill").as_posix(),
        "bronze": (bronze / "*" / "*.parquet").as_posix(),
        "gold": gold.as_posix(),
    }
    raw_size = size_mb(raw.parent, raw.name) if "*" in raw.name else size_mb(raw)
    sizes = {"raw": raw_size, "bronze": size_mb(bronze), "gold": size_mb(gold)}
    out.mkdir(parents=True, exist_ok=True)

    for q in QUERIES:
        for layer in LAYERS:
            runs = []
            for _ in range(args.runs):
                proc = subprocess.run(
                    [sys.executable, "-m", "benchmarks.run_one", "--layer", layer, "--query", q,
                     "--paths", json.dumps(paths)],
                    capture_output=True, text=True, check=True, cwd=REPO_ROOT,
                )  # fmt: skip
                runs.append(json.loads(proc.stdout.strip().splitlines()[-1]))
            secs = [r["seconds"] for r in runs]
            rec = {
                "query": q,
                "layer": layer,
                "runs": args.runs,
                "first_run_s": secs[0],
                "median_s": statistics.median(secs),
                "p95_s": p95(secs),
                "peak_rss_mb": max(r["peak_rss_mb"] for r in runs),
                "layer_size_mb": sizes[layer],
                "rows": runs[0]["rows"],
                "digest": runs[0]["digest"],
                "threads": 4,
                "source": str(raw.name) if layer == "raw" else layer,
            }
            (out / f"{q}__{layer}.json").write_text(json.dumps(rec, indent=2))
            print(q, layer, f"median={rec['median_s']:.3f}s", flush=True)
    write_report(out, out / "report.md" if args.fixture else Path(__file__).parent / "report.md")


if __name__ == "__main__":
    main()
