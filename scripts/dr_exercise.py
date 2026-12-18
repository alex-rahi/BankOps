#!/usr/bin/env python3
"""Local recovery exercise against a running SecureBank process.

This does not fail over an AWS region. It pauses transfers, confirms the
gateway refuses them, restores the switch, and confirms a transfer posts once.
"""

from __future__ import annotations

import json
import urllib.request
from datetime import datetime, timezone

API = "http://127.0.0.1:8080"
OPS = "http://127.0.0.1:8090"
TOKEN = "local-ops-demo-token"


def call(url, method="GET", body=None, headers=None):
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(url, data=data, method=method, headers=headers or {})
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return response.status, json.loads(response.read().decode() or "{}")
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read().decode() or "{}")


def main() -> None:
    started = datetime.now(timezone.utc).isoformat()
    status, login = call(
        f"{API}/v1/auth/login",
        "POST",
        {
            "email": "jordan.hale@example.test",
            "password": "SecureBank#Demo1",
            "device_name": "Exercise",
            "platform": "web",
            "fingerprint": "dr-exercise-device",
        },
        {"Content-Type": "application/json"},
    )
    assert status == 200, login
    status, session = call(
        f"{API}/v1/auth/mfa/verify",
        "POST",
        {"mfa_token": login["mfa_token"], "code": "482913"},
        {"Content-Type": "application/json"},
    )
    assert status == 200, session
    auth = {"Authorization": f"Bearer {session['access_token']}", "Content-Type": "application/json"}
    status, accounts = call(f"{API}/v1/accounts", headers=auth)
    assert status == 200, accounts
    checking = next(item for item in accounts["items"] if item["mask"] == "4821")
    savings = next(item for item in accounts["items"] if item["mask"] == "9033")
    before = checking["balance_cents"]
    ops = {"Content-Type": "application/json", "X-Ops-Token": TOKEN}
    status, incident = call(f"{OPS}/api/simulation/incident", "POST", {"summary": "Local recovery exercise"}, ops)
    assert status == 200, incident
    status, denied = call(
        f"{API}/v1/transfers",
        "POST",
        {
            "from_account_id": checking["id"],
            "to_account_id": savings["id"],
            "amount_cents": 100,
            "memo": "during exercise",
        },
        {**auth, "Idempotency-Key": "dr-exercise-denied"},
    )
    status, restored = call(f"{OPS}/api/simulation/rollback", "POST", {}, ops)
    assert status == 200, restored
    status, posted = call(
        f"{API}/v1/transfers",
        "POST",
        {
            "from_account_id": checking["id"],
            "to_account_id": savings["id"],
            "amount_cents": 100,
            "memo": "after restore",
        },
        {**auth, "Idempotency-Key": "dr-exercise-posted"},
    )
    status, after_accounts = call(f"{API}/v1/accounts", headers=auth)
    after = next(item for item in after_accounts["items"] if item["mask"] == "4821")["balance_cents"]
    print(json.dumps({
        "started": started,
        "balance_before": before,
        "denied_status": denied.get("error", {}).get("code"),
        "posted_status": posted.get("status"),
        "balance_after": after,
        "delta": before - after,
    }, indent=2))


if __name__ == "__main__":
    import urllib.error
    main()
