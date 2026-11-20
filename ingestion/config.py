"""Settings for ingestion. Read from environment / .env, never hard-coded."""

from pathlib import Path

from pydantic import BaseModel
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    data_dir: Path = REPO_ROOT / "data"
    duckdb_memory_limit: str = "4GB"
    duckdb_threads: int = 8

    @property
    def raw_dir(self) -> Path:
        return self.data_dir / "raw"

    @property
    def bronze_dir(self) -> Path:
        return self.data_dir / "bronze"

    @property
    def quarantine_dir(self) -> Path:
        return self.data_dir / "quarantine"

    @property
    def tmp_dir(self) -> Path:
        return self.data_dir / "tmp"

    @property
    def logs_dir(self) -> Path:
        return self.data_dir / "logs"


class Reconciliation(BaseModel):
    """One ingest run. `raw = bronze + quarantine` must hold exactly."""

    month: str
    rows_raw: int
    rows_bronze: int
    rows_quarantine: int
    quarantine_by_reason: dict[str, int]
    partition_hashes: dict[str, str]
    seconds: float
    peak_rss_mb: float

    @property
    def balanced(self) -> bool:
        return self.rows_raw == self.rows_bronze + self.rows_quarantine
