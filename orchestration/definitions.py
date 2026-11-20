"""Dagster: monthly Bronze asset -> dbt models (each model an asset, each test a check)."""

from collections.abc import Iterator
from datetime import datetime
from pathlib import Path

from dagster import (
    AssetExecutionContext,
    AssetKey,
    Definitions,
    MonthlyPartitionsDefinition,
    asset,
)
from dagster_dbt import DbtCliResource, DbtProject, dbt_assets

from ingestion.bronze import find_raw, ingest_month
from ingestion.config import Settings

REPO_ROOT = Path(__file__).resolve().parent.parent
months = MonthlyPartitionsDefinition(start_date="2019-10-01", end_date="2019-12-01")


@asset(key=AssetKey(["bronze", "events"]), partitions_def=months, group_name="bronze")
def bronze_events(context: AssetExecutionContext) -> None:
    """Raw CSV -> Bronze Parquet + quarantine for one month. Safe to re-run."""
    settings = Settings()
    month = datetime.strptime(context.partition_key, "%Y-%m-%d").strftime("%Y-%b")
    rec = ingest_month(find_raw(settings, month), month, settings)
    context.add_output_metadata(
        {
            "rows_raw": rec.rows_raw,
            "rows_bronze": rec.rows_bronze,
            "rows_quarantine": rec.rows_quarantine,
            "peak_rss_mb": rec.peak_rss_mb,
        }
    )


dbt_project = DbtProject(
    project_dir=REPO_ROOT / "dbt",
    profiles_dir=REPO_ROOT / "dbt",
    target_path=Path("../data/tmp/dbt_target"),
)
dbt_project.prepare_if_dev()


@dbt_assets(manifest=dbt_project.manifest_path)
def clickstream_dbt_assets(context: AssetExecutionContext, dbt: DbtCliResource) -> Iterator[object]:
    yield from dbt.cli(["build"], context=context).stream()


defs = Definitions(
    assets=[bronze_events, clickstream_dbt_assets],
    resources={"dbt": DbtCliResource(project_dir=dbt_project)},
)
