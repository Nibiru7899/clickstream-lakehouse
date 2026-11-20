"""Copy the generated benchmark tables into README.md between markers. No hand-typed numbers.

Markers in README.md:  <!-- bench:start -->  ...  <!-- bench:end -->
Run after `make bench` (the Makefile does this).
"""

import re
from pathlib import Path

from ingestion.config import REPO_ROOT

START = "<!-- bench:start -->"
END = "<!-- bench:end -->"


def inject(readme: Path, report: Path) -> bool:
    """Return True if the README changed. Raises if the markers are missing."""
    text = readme.read_text(encoding="utf-8")
    if START not in text or END not in text:
        raise ValueError(f"README is missing the {START} / {END} markers")
    body = report.read_text(encoding="utf-8")
    # Demote the report headings so they nest under the README section.
    body = re.sub(r"^# ", "### ", body, flags=re.MULTILINE)
    body = re.sub(r"^## ", "#### ", body, flags=re.MULTILINE)
    block = f"{START}\n\n{body.strip()}\n\n{END}"
    pattern = re.compile(re.escape(START) + r".*?" + re.escape(END), re.DOTALL)
    new = pattern.sub(lambda _: block, text)
    if new == text:
        return False
    readme.write_text(new, encoding="utf-8")
    return True


def main() -> None:
    changed = inject(REPO_ROOT / "README.md", REPO_ROOT / "benchmarks" / "report.md")
    print("README updated" if changed else "README already up to date")


if __name__ == "__main__":
    main()
