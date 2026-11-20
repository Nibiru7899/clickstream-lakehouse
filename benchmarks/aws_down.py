"""Tear everything down: terraform destroy, then confirm the state is empty. Needs --yes."""

import argparse
import subprocess
import sys

from ingestion.config import REPO_ROOT

TF = REPO_ROOT / "infra" / "terraform"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--yes", action="store_true")
    args = ap.parse_args()
    if not args.yes:
        print("Refusing: pass --yes (destroys AWS resources).")
        return 2
    subprocess.run(["terraform", "destroy", "-auto-approve", "-input=false"], cwd=TF, check=True)
    state = subprocess.run(
        ["terraform", "state", "list"], cwd=TF, capture_output=True, text=True, check=False
    )
    print("remaining resources:", state.stdout.strip() or "none")
    return 0 if not state.stdout.strip() else 1


if __name__ == "__main__":
    sys.exit(main())
