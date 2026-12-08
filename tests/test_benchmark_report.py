import json
from pathlib import Path

import pytest

from benchmarks.inject_readme import END, START, inject
from benchmarks.report import write_report
from benchmarks.run import p95


def _rec(query: str, layer: str, digest: str, median: float) -> dict[str, object]:
    return {
        "query": query,
        "layer": layer,
        "median_s": median,
        "p95_s": median * 1.5,
        "first_run_s": median * 2,
        "peak_rss_mb": 123.4,
        "layer_size_mb": 5.0,
        "rows": 7,
        "digest": digest,
    }


def test_report_flags_unequal_results(tmp_path: Path) -> None:
    recs = [
        _rec("daily_funnel", "gold", "a", 0.1),
        _rec("daily_funnel", "bronze", "a", 1.0),
        _rec("daily_funnel", "raw", "DIFFERENT", 5.0),
    ]
    for r in recs:
        (tmp_path / f"{r['query']}__{r['layer']}.json").write_text(json.dumps(r))
    target = tmp_path / "report.md"
    write_report(tmp_path, target)
    text = target.read_text()
    assert "| Bronze Parquet | 1.000 | 5.0x |" in text
    assert text.count("| yes |") == 2  # gold vs itself, and bronze
    assert text.count("| NO |") == 1  # raw differs from gold


def test_p95_small_n() -> None:
    assert p95([1.0, 2.0, 3.0, 4.0, 5.0]) == 5.0
    assert p95([3.0]) == 3.0


def test_inject_replaces_between_markers_only(tmp_path: Path) -> None:
    readme = tmp_path / "README.md"
    report = tmp_path / "report.md"
    readme.write_text(f"intro\n{START}\nold numbers\n{END}\noutro\n", encoding="utf-8")
    report.write_text("# Benchmark report\n\n## q\n\n| a |\n", encoding="utf-8")
    assert inject(readme, report) is True
    out = readme.read_text(encoding="utf-8")
    assert "old numbers" not in out
    assert out.startswith("intro\n") and out.endswith("outro\n")
    assert "### Benchmark report" in out
    assert inject(readme, report) is False  # idempotent


def test_inject_requires_markers(tmp_path: Path) -> None:
    readme = tmp_path / "README.md"
    readme.write_text("no markers here", encoding="utf-8")
    report = tmp_path / "report.md"
    report.write_text("# x\n", encoding="utf-8")
    with pytest.raises(ValueError):
        inject(readme, report)


def test_report_includes_athena_section_when_present(tmp_path: Path) -> None:
    (tmp_path / "daily_funnel__gold.json").write_text(
        json.dumps(_rec("daily_funnel", "gold", "a", 0.1))
    )
    athena = tmp_path / "athena"
    athena.mkdir()
    (athena / "daily_funnel.json").write_text(
        json.dumps(
            {"query": "daily_funnel", "bytes_scanned": 12200, "engine_ms": 527, "usd": 6.1e-08}
        )
    )
    (athena / "parity.json").write_text(
        json.dumps(
            {"fct_funnel_daily": {"athena": ["61", "5"], "duckdb": ["61", "5"], "equal": True}}
        )
    )
    target = tmp_path / "report.md"
    write_report(tmp_path, target)
    text = target.read_text(encoding="utf-8")
    assert "## Athena on S3 Gold" in text
    assert "| daily funnel | 12,200 | 527 |" in text
    assert "| fct_funnel_daily | 61 / 5 | 61 / 5 | yes |" in text
