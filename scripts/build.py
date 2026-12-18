#!/usr/bin/env python3
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    subprocess.run(["docker", "compose", "build"], cwd=ROOT, check=True)


if __name__ == "__main__":
    main()
