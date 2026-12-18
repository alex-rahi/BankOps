#!/usr/bin/env python3
"""Call a local operations action. Used by make targets."""

from __future__ import annotations

import json
import os
import sys
import urllib.request

TOKEN = os.environ.get("OPS_API_TOKEN", "local-ops-demo-token")


def post(path: str, payload: dict) -> None:
    request = urllib.request.Request(
        f"http://127.0.0.1:8090{path}",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json", "X-Ops-Token": TOKEN},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=10) as response:
        print(response.read().decode())


if __name__ == "__main__":
    action = sys.argv[1]
    if action == "incident":
        post("/api/simulation/incident", {"summary": "Local exercise: transfer processing paused"})
    elif action == "rollback":
        post("/api/simulation/rollback", {})
    elif action == "deploy":
        post("/api/simulation/deploy", {"service": "platform", "version": "local"})
    else:
        raise SystemExit(f"Unknown action {action}")
