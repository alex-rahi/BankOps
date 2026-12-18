#!/usr/bin/env python3
"""Stop the local stack and delete its Docker volumes."""

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
subprocess.run(["docker", "compose", "down", "-v", "--remove-orphans"], cwd=ROOT, check=True)
print("Local containers and volumes removed. Source files were left in place.")
