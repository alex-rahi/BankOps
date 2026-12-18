#!/usr/bin/env python3
"""Run the platform without Docker.

Each service listens on its own port and shares one in-process session store.
SQLite files live in artifacts/local. This is the fallback when Docker is not running.
"""

from __future__ import annotations

import signal
import sys
import threading
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for package in ("common", "auth", "accounts", "transactions", "transfers", "notifications", "audit", "gateway", "ops"):
    sys.path.insert(0, str(ROOT / "services" / package))

import uvicorn

from account_service.main import create_app as create_accounts
from audit_service.main import create_app as create_audit
from auth_service.main import create_app as create_auth
from gateway_service.main import create_app as create_gateway
from notification_service.main import create_app as create_notifications
from ops_service.main import create_app as create_ops
from securebank_common.config import Settings
from securebank_common.redis_client import MemoryRedis
from transaction_service.main import create_app as create_transactions
from transfer_service.main import create_app as create_transfers

DATA = ROOT / "artifacts" / "local"


def main() -> None:
    DATA.mkdir(parents=True, exist_ok=True)
    store = MemoryRedis()
    common = dict(
        redis_url="memory",
        jwt_secret="local-dev-only-change-me",
        internal_service_token="local-dev-internal-token",
        ops_api_token="local-ops-demo-token",
        seed_on_start=True,
        bcrypt_rounds=6,
        environment="local",
        demo_mode=True,
        auth_url="http://127.0.0.1:8001",
        accounts_url="http://127.0.0.1:8002",
        transactions_url="http://127.0.0.1:8003",
        transfers_url="http://127.0.0.1:8004",
        notifications_url="http://127.0.0.1:8005",
        audit_url="http://127.0.0.1:8006",
        gateway_url="http://127.0.0.1:8080",
        ops_state_path=str(ROOT / "artifacts" / "ops" / "state.json"),
    )
    specs = [
        (8001, "auth", create_auth),
        (8002, "accounts", create_accounts),
        (8003, "transactions", create_transactions),
        (8004, "transfers", create_transfers),
        (8005, "notifications", create_notifications),
        (8006, "audit", create_audit),
        (8080, "gateway", create_gateway),
        (8090, "ops", create_ops),
    ]
    threads = []
    for port, name, factory in specs:
        settings = Settings(service_name=name, database_url=f"sqlite:///{DATA / (name + '.db')}", **common)
        app = factory(settings=settings, redis_store=store)

        def run(application=app, listen_port=port) -> None:
            uvicorn.run(application, host="127.0.0.1", port=listen_port, log_level="warning")

        thread = threading.Thread(target=run, name=name, daemon=True)
        thread.start()
        threads.append(thread)
    for _ in range(60):
        try:
            with urllib.request.urlopen("http://127.0.0.1:8080/health", timeout=1) as response:
                if response.status == 200:
                    break
        except Exception:
            time.sleep(0.5)
    else:
        raise SystemExit("Gateway did not become healthy.")
    print(
        """
SecureBank local processes are running. Docker is not required for this mode.
Sessions live in process memory and reset when this command stops.

Mobile API   http://127.0.0.1:8080/docs
Operations   http://127.0.0.1:8090

Demo customer  jordan.hale@example.test
Password       SecureBank#Demo1
Simulated MFA  482913
"""
    )
    stop = threading.Event()

    def request_stop(_signum, _frame) -> None:
        stop.set()

    signal.signal(signal.SIGINT, request_stop)
    signal.signal(signal.SIGTERM, request_stop)
    stop.wait()


if __name__ == "__main__":
    main()
