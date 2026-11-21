"""Export Gold marts to Parquet and sync them to S3. COSTS MONEY (tiny). Needs --yes.

Run only after the human approved `terraform apply`. Reads the bucket name from S3_BUCKET.
"""

import argparse
import os
import subprocess
import sys

import duckdb

from ingestion.config import Settings

PARTITIONED = ["fct_funnel_daily", "fct_cart_abandonment"]
FLAT = ["fct_cohort_retention_weekly", "fct_session_funnel", "dim_products", "dim_users"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--yes", action="store_true", help="confirm that AWS spend is approved")
    args = ap.parse_args()
    bucket = os.environ.get("S3_BUCKET", "")
    if not args.yes or not bucket:
        print("Refusing: pass --yes and set S3_BUCKET (ask the human first).")
        return 2
    s = Settings()
    out = s.tmp_dir / "gold_export"
    out.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect((s.data_dir / "gold.duckdb").as_posix(), read_only=True)
    for t in PARTITIONED:
        con.execute(
            f"COPY {t} TO '{(out / t).as_posix()}' (FORMAT parquet, COMPRESSION zstd, "
            "PARTITION_BY (event_date), OVERWRITE_OR_IGNORE true)"
        )
    for t in FLAT:
        (out / t).mkdir(parents=True, exist_ok=True)
        con.execute(
            f"COPY {t} TO '{(out / t / 'data.parquet').as_posix()}' (FORMAT parquet, COMPRESSION zstd)"
        )
    profile = os.environ.get("AWS_PROFILE", "capstone")
    subprocess.run(
        ["aws", "s3", "sync", str(out), f"s3://{bucket}/gold", "--delete", "--profile", profile],
        check=True,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
