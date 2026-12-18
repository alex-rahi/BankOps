#!/usr/bin/env python3
"""Create a local virtualenv and install pinned dependencies."""

from __future__ import annotations

import subprocess
import sys
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VENV = ROOT / ".venv"
PYTHON = VENV / "Scripts" / "python.exe" if sys.platform == "win32" else VENV / "bin" / "python"


def main() -> None:
    if not PYTHON.exists():
        venv.create(VENV, with_pip=True)
    subprocess.run([str(PYTHON), "-m", "pip", "install", "--upgrade", "pip"], cwd=ROOT, check=True)
    subprocess.run([str(PYTHON), "-m", "pip", "install", "-r", "requirements-dev.txt"], cwd=ROOT, check=True)
    freeze = subprocess.check_output([str(PYTHON), "-m", "pip", "freeze"], cwd=ROOT, text=True)
    (ROOT / "requirements.lock").write_text(freeze, encoding="utf-8")
    print("Setup complete. Activate .venv before make test, or run make test with that interpreter on PATH.")


if __name__ == "__main__":
    main()
