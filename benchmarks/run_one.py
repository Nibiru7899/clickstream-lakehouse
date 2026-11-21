"""One measured run in its own process (clean peak RSS). Prints one JSON line."""

import argparse
import hashlib
import json
import time

import duckdb
import psutil

from benchmarks.queries import sql

THREADS = 4
MEMORY = "4GB"


def digest(rows: list[tuple[object, ...]]) -> str:
    norm = [tuple(round(v, 6) if isinstance(v, float) else str(v) for v in r) for r in rows]
    return hashlib.md5(repr(norm).encode()).hexdigest()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--layer", required=True)
    ap.add_argument("--query", required=True)
    ap.add_argument("--paths", required=True, help="JSON: raw, bronze, gold")
    a = ap.parse_args()
    paths = json.loads(a.paths)
    gold = a.layer == "gold"
    con = duckdb.connect(paths["gold"] if gold else ":memory:", read_only=gold)
    con.execute(f"SET memory_limit='{MEMORY}'")
    con.execute(f"SET temp_directory='{paths['spill']}'")
    con.execute(f"SET threads={THREADS}")
    text = sql(a.query, a.layer, paths)
    start = time.perf_counter()
    rows = con.execute(text).fetchall()
    seconds = time.perf_counter() - start
    mem = psutil.Process().memory_info()
    print(
        json.dumps(
            {
                "seconds": seconds,
                "peak_rss_mb": float(getattr(mem, "peak_wset", mem.rss)) / 1024 / 1024,
                "rows": len(rows),
                "digest": digest(rows),
            }
        )
    )


if __name__ == "__main__":
    main()
