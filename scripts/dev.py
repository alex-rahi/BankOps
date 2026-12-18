#!/usr/bin/env python3
"""Build and start the local Docker Compose stack."""

from __future__ import annotations

import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def wait(url: str, attempts: int = 60) -> None:
    for _ in range(attempts):
        try:
            with urllib.request.urlopen(url, timeout=2) as response:
                if response.status < 500:
                    return
        except (urllib.error.URLError, TimeoutError):
            time.sleep(2)
    raise SystemExit(f"Timed out waiting for {url}")


def docker_available() -> bool:
    try:
        completed = subprocess.run(["docker", "info"], cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except FileNotFoundError:
        return False
    return completed.returncode == 0


def main() -> None:
    if not docker_available():
        print("Docker is not available. Starting the local process stack.")
        subprocess.run([sys.executable, str(ROOT / "scripts" / "serve_local.py")], cwd=ROOT, check=True)
        return
    subprocess.run(["docker", "compose", "up", "--build", "-d"], cwd=ROOT, check=True)
    wait("http://127.0.0.1:8080/ready")
    wait("http://127.0.0.1:8090/health")
    print(
        """
SecureBank is running locally with synthetic data.

Mobile API      http://127.0.0.1:8080/docs
Operations      http://127.0.0.1:8090
Prometheus      http://127.0.0.1:9090
Grafana         http://127.0.0.1:3000   admin / securebank

Demo customer   jordan.hale@example.test
Password        SecureBank#Demo1
Simulated MFA   482913

Other synthetic profiles are listed in the README.
Store distribution and AWS apply are not part of this command.
"""
    )


if __name__ == "__main__":
    main()
