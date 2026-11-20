"""Run the Gold queries on Athena, record bytes scanned and cost, and check parity with local
DuckDB (row counts and sums). Needs --yes. Workgroup caps each query at 1 GB."""

import argparse
import json
import os
import sys
import time
from pathlib import Path

import boto3
import duckdb

from benchmarks.queries import GOLD, QUERIES
from ingestion.config import Settings

USD_PER_TB = 5.0  # verify the ap-south-1 price before quoting
PARITY = {
    "fct_funnel_daily": "sum(revenue)",
    "fct_cart_abandonment": "sum(abandoned_value)",
    "fct_cohort_retention_weekly": "sum(active_users)",
}


def run(client: object, sql: str, workgroup: str) -> dict[str, object]:
    c = client  # boto3 client, untyped
    qid = c.start_query_execution(
        QueryString=sql, QueryExecutionContext={"Database": "clickstream_gold"}, WorkGroup=workgroup
    )["QueryExecutionId"]  # type: ignore[attr-defined]
    while True:
        q = c.get_query_execution(QueryExecutionId=qid)["QueryExecution"]  # type: ignore[attr-defined]
        if q["Status"]["State"] in ("SUCCEEDED", "FAILED", "CANCELLED"):
            break
        time.sleep(1)
    if q["Status"]["State"] != "SUCCEEDED":
        raise RuntimeError(q["Status"].get("StateChangeReason", q["Status"]["State"]))
    rows = c.get_query_results(QueryExecutionId=qid)["ResultSet"]["Rows"]  # type: ignore[attr-defined]
    stats = q["Statistics"]
    return {
        "rows": [[d.get("VarCharValue") for d in r["Data"]] for r in rows[1:]],
        "bytes_scanned": stats["DataScannedInBytes"],
        "engine_ms": stats["EngineExecutionTimeInMillis"],
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--yes", action="store_true")
    args = ap.parse_args()
    if not args.yes:
        print("Refusing: pass --yes (ask the human first).")
        return 2
    session = boto3.Session(profile_name=os.environ.get("AWS_PROFILE", "capstone"))
    client = session.client("athena", region_name=os.environ.get("AWS_REGION", "ap-south-1"))
    out = Path(__file__).parent / "results" / "athena"
    out.mkdir(parents=True, exist_ok=True)
    local = duckdb.connect((Settings().data_dir / "gold.duckdb").as_posix(), read_only=True)
    for q in QUERIES:
        r = run(client, GOLD[q], "clickstream-bench")
        r["usd"] = float(r["bytes_scanned"]) / 1e12 * USD_PER_TB  # type: ignore[arg-type]
        (out / f"{q}.json").write_text(
            json.dumps({"query": q, **{k: v for k, v in r.items() if k != "rows"}}, indent=2)
        )
    parity = {}
    for table, agg in PARITY.items():
        a = run(client, f"select count(*), {agg} from {table}", "clickstream-bench")["rows"][0]  # type: ignore[index]
        b = local.execute(f"select count(*), {agg} from {table}").fetchone()
        parity[table] = {
            "athena": a,
            "duckdb": [str(x) for x in b or []],
            "equal": [str(x) for x in a] == [str(x) for x in b or []],
        }
    (out / "parity.json").write_text(json.dumps(parity, indent=2))
    print(json.dumps(parity, indent=2))
    return 0 if all(v["equal"] for v in parity.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
