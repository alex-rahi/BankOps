#!/usr/bin/env python3
"""Record a local deployment after the compose stack is healthy.

This does not deploy to AWS, TestFlight, or Google Play.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    subprocess.run([sys.executable, str(ROOT / "scripts" / "dev.py")], cwd=ROOT, check=True)
    subprocess.run([sys.executable, str(ROOT / "scripts" / "ops_action.py"), "deploy"], cwd=ROOT, check=True)


if __name__ == "__main__":
    main()
