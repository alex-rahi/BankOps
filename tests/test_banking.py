"""API tests against the in-process service stack.

These tests hit the real gateway, services, SQLAlchemy models, and session store.
External GitLab, AWS, and mobile-store calls are not involved.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

import httpx
import jwt
import pytest
from fastapi.testclient import TestClient

from account_service.main import create_app as create_accounts
from account_service.seed import seed as seed_accounts
from audit_service.main import create_app as create_audit
from audit_service.seed import seed as seed_audit
from auth_service.main import create_app as create_auth
from auth_service.seed import seed as seed_auth
from gateway_service.main import create_app as create_gateway
from notification_service.main import create_app as create_notifications
from notification_service.seed import seed as seed_notifications
from securebank_common.bootstrap import assert_runtime_safety, bootstrap
from securebank_common.config import Settings
from securebank_common.http import clear_transports, register_transport
from securebank_common.redis_client import MemoryRedis
from securebank_common.seeddata import LEDGERS, account_id, ending_balance, stable_id, transaction_id, user_id
from transaction_service.main import create_app as create_transactions
from transaction_service.seed import seed as seed_transactions
from transfer_service.main import create_app as create_transfers
from transfer_service.seed import seed as seed_transfers

SECRET = "test-secret-value-not-production"
INTERNAL = "test-internal-token-value"


def build_stack(tmp_path, **overrides):
    store = MemoryRedis()
    common = dict(
        redis_url="memory",
        jwt_secret=SECRET,
        internal_service_token=INTERNAL,
        seed_on_start=True,
        bcrypt_rounds=4,
        environment="test",
        demo_mode=True,
        idle_timeout_seconds=900,
        auth_url="http://auth",
        accounts_url="http://accounts",
        transactions_url="http://transactions",
        transfers_url="http://transfers",
        notifications_url="http://notifications",
        audit_url="http://audit",
        login_rate_limit=50,
        transfer_rate_limit=50,
    )
    common.update(overrides)
    specs = [
        ("auth", create_auth, seed_auth, "auth.db"),
        ("accounts", create_accounts, seed_accounts, "accounts.db"),
        ("transactions", create_transactions, seed_transactions, "transactions.db"),
        ("transfers", create_transfers, seed_transfers, "transfers.db"),
        ("notifications", create_notifications, seed_notifications, "notifications.db"),
        ("audit", create_audit, seed_audit, "audit.db"),
        ("gateway", create_gateway, None, "gateway.db"),
    ]
    apps = {}
    for name, factory, seed, filename in specs:
        settings = Settings(service_name=name, database_url=f"sqlite:///{tmp_path / filename}", **common)
        app = factory(settings=settings, redis_store=store)
        if seed is not None:
            bootstrap(app, seed)
        else:
            bootstrap(app, None)
        apps[name] = app
        register_transport(f"http://{name}", httpx.ASGITransport(app=app))
    return apps, store


@pytest.fixture
def stack(tmp_path):
    clear_transports()
    apps, store = build_stack(tmp_path)
    with TestClient(apps["gateway"]) as client:
        yield client, store
    clear_transports()


def sign_in(client, email, password, code, fingerprint):
    started = client.post(
        "/v1/auth/login",
        json={
            "email": email,
            "password": password,
            "device_name": "Pytest Device",
            "platform": "web",
            "fingerprint": fingerprint,
        },
    )
    assert started.status_code == 200, started.text
    assert "mfa_token" in started.json()
    assert "482913" not in started.text
    verified = client.post(
        "/v1/auth/mfa/verify",
        json={"mfa_token": started.json()["mfa_token"], "code": code},
    )
    assert verified.status_code == 200, verified.text
    body = verified.json()
    assert body["token_type"] == "bearer"
    return body


def auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def test_seed_balances_are_positive_and_reconcile():
    for key, ledger in LEDGERS.items():
        balance = ending_balance(key)
        net = ledger["opening_cents"]
        for row in ledger["transactions"]:
            net += row[2] if row[1] == "credit" else -row[2]
        assert balance == net
        assert balance > 0


def test_production_refuses_demo_secrets():
    with pytest.raises(RuntimeError):
        assert_runtime_safety(
            Settings(
                environment="production",
                demo_mode=True,
                jwt_secret="x" * 40,
                internal_service_token="y" * 40,
                database_url="postgresql+psycopg://example",
            )
        )


def test_login_mfa_overview_and_correlation(stack):
    client, _store = stack
    session = sign_in(client, "jordan.hale@example.test", "SecureBank#Demo1", "482913", "jordan-device-1")
    headers = auth(session["access_token"])
    headers["X-Correlation-ID"] = "corr-test-123"
    overview = client.get("/v1/overview", headers=headers)
    assert overview.status_code == 200, overview.text
    assert overview.headers["x-correlation-id"] == "corr-test-123"
    body = overview.json()
    assert body["customer_name"] == "Jordan Hale"
    assert body["simulation"] is True
    assert len(body["accounts"]) == 2
    checking = next(item for item in body["accounts"] if item["mask"] == "4821")
    assert checking["balance_cents"] == ending_balance("jordan-checking")
    assert "account_number" not in checking
    assert body["recent_transactions"]
    denied = client.post(
        "/v1/auth/login",
        json={
            "email": "jordan.hale@example.test",
            "password": "wrong-password-1",
            "device_name": "Pytest Device",
            "platform": "web",
            "fingerprint": "jordan-device-1",
        },
    )
    assert denied.status_code == 401
    assert denied.json()["error"]["code"] == "INVALID_CREDENTIALS"


def test_transfer_is_idempotent_and_conserves_money(stack):
    client, _store = stack
    session = sign_in(client, "jordan.hale@example.test", "SecureBank#Demo1", "482913", "jordan-device-2")
    headers = auth(session["access_token"])
    checking = account_id("jordan-checking")
    savings = account_id("jordan-savings")
    before = client.get("/v1/accounts", headers=headers).json()["items"]
    before_map = {item["id"]: item["balance_cents"] for item in before}
    payload = {"from_account_id": checking, "to_account_id": savings, "amount_cents": 2500, "memo": "Rent buffer"}
    idem = {"Idempotency-Key": "transfer-demo-2500"}
    first = client.post("/v1/transfers", headers={**headers, **idem}, json=payload)
    assert first.status_code == 201, first.text
    assert first.json()["status"] == "completed"
    second = client.post("/v1/transfers", headers={**headers, **idem}, json=payload)
    assert second.status_code == 200, second.text
    assert second.json()["id"] == first.json()["id"]
    after = {item["id"]: item["balance_cents"] for item in client.get("/v1/accounts", headers=headers).json()["items"]}
    assert after[checking] == before_map[checking] - 2500
    assert after[savings] == before_map[savings] + 2500
    assert sum(after.values()) == sum(before_map.values())
    history = client.get("/v1/transactions", headers=headers, params={"q": "Holiday Savings", "category": "transfer"})
    assert history.status_code == 200
    assert history.json()["total"] >= 1


def test_insufficient_funds_does_not_change_balance(tmp_path):
    clear_transports()
    apps, _store = build_stack(tmp_path, transfer_max_cents=20_000_000, transfer_daily_limit_cents=20_000_000)
    with TestClient(apps["gateway"]) as client:
        session = sign_in(client, "jordan.hale@example.test", "SecureBank#Demo1", "482913", "jordan-device-3")
        headers = auth(session["access_token"])
        checking = account_id("jordan-checking")
        savings = account_id("jordan-savings")
        before = client.get(f"/v1/accounts/{checking}", headers=headers).json()["balance_cents"]
        response = client.post(
            "/v1/transfers",
            headers={**headers, "Idempotency-Key": "transfer-too-large"},
            json={
                "from_account_id": checking,
                "to_account_id": savings,
                "amount_cents": before + 1,
                "memo": "Too much",
            },
        )
        assert response.status_code == 422, response.text
        assert response.json()["error"]["code"] == "INSUFFICIENT_FUNDS"
        assert client.get(f"/v1/accounts/{checking}", headers=headers).json()["balance_cents"] == before
    clear_transports()


def test_customer_cannot_reach_another_customers_accounts(stack):
    client, _store = stack
    jordan = sign_in(client, "jordan.hale@example.test", "SecureBank#Demo1", "482913", "jordan-device-4")
    priya = sign_in(client, "priya.nair@example.test", "SecureBank#Demo1", "193847", "priya-device-1")
    foreign = client.get(f"/v1/accounts/{account_id('jordan-checking')}", headers=auth(priya["access_token"]))
    assert foreign.status_code == 404
    stolen = client.post(
        "/v1/transfers",
        headers={**auth(priya["access_token"]), "Idempotency-Key": "transfer-steal-01"},
        json={
            "from_account_id": account_id("jordan-checking"),
            "to_account_id": account_id("priya-savings"),
            "amount_cents": 100,
            "memo": "nope",
        },
    )
    assert stolen.status_code == 404
    hidden = client.get(f"/v1/transactions/{transaction_id('jordan-checking', 0)}", headers=auth(priya["access_token"]))
    assert hidden.status_code == 404
    own = client.get("/v1/accounts", headers=auth(jordan["access_token"]))
    assert own.status_code == 200
    assert {item["mask"] for item in own.json()["items"]} == {"4821", "9033"}


def test_session_logout_expiry_and_idle_timeout(stack):
    client, store = stack
    session = sign_in(client, "jordan.hale@example.test", "SecureBank#Demo1", "482913", "jordan-device-5")
    token = session["access_token"]
    assert client.get("/v1/auth/session", headers=auth(token)).status_code == 200
    logged_out = client.post("/v1/auth/logout", headers=auth(token), json={"refresh_token": session["refresh_token"]})
    assert logged_out.status_code == 200
    revoked = client.get("/v1/accounts", headers=auth(token))
    assert revoked.status_code == 401
    assert revoked.json()["error"]["code"] == "TOKEN_REVOKED"

    expired = jwt.encode(
        {
            "sub": user_id("jordan"),
            "role": "customer",
            "email": "jordan.hale@example.test",
            "name": "Jordan Hale",
            "device_id": "none",
            "jti": "expired-jti",
            "type": "access",
            "iat": 1,
            "exp": 1,
        },
        SECRET,
        algorithm="HS256",
    )
    assert client.get("/v1/accounts", headers=auth(expired)).status_code == 401

    again = sign_in(client, "jordan.hale@example.test", "SecureBank#Demo1", "482913", "jordan-device-5")
    payload = jwt.decode(again["access_token"], SECRET, algorithms=["HS256"])
    raw = json.loads(store.get(f"session:{payload['jti']}"))
    raw["last_seen"] = (datetime.now(timezone.utc) - timedelta(hours=2)).isoformat()
    store.set(f"session:{payload['jti']}", json.dumps(raw), ex=900)
    idle = client.get("/v1/accounts", headers=auth(again["access_token"]))
    assert idle.status_code == 401
    assert idle.json()["error"]["code"] == "SESSION_IDLE_EXPIRED"
    refreshed = client.post("/v1/auth/refresh", json={"refresh_token": again["refresh_token"]})
    assert refreshed.status_code == 401


def test_deposit_posts_small_amounts_and_holds_large_amounts(stack):
    client, _store = stack
    session = sign_in(client, "priya.nair@example.test", "SecureBank#Demo1", "193847", "priya-device-2")
    headers = auth(session["access_token"])
    account = account_id("priya-checking")
    before = client.get(f"/v1/accounts/{account}", headers=headers).json()["balance_cents"]
    posted = client.post(
        "/v1/deposits",
        headers={**headers, "Idempotency-Key": "deposit-small-01"},
        json={
            "account_id": account,
            "amount_cents": 15_000,
            "front_image_token": "simulated-front",
            "back_image_token": "simulated-back",
        },
    )
    assert posted.status_code == 201, posted.text
    assert posted.json()["status"] == "posted"
    replay = client.post(
        "/v1/deposits",
        headers={**headers, "Idempotency-Key": "deposit-small-01"},
        json={
            "account_id": account,
            "amount_cents": 15_000,
            "front_image_token": "simulated-front",
            "back_image_token": "simulated-back",
        },
    )
    assert replay.status_code == 200
    assert replay.json()["id"] == posted.json()["id"]
    assert client.get(f"/v1/accounts/{account}", headers=headers).json()["balance_cents"] == before + 15_000
    held = client.post(
        "/v1/deposits",
        headers={**headers, "Idempotency-Key": "deposit-large-01"},
        json={
            "account_id": account,
            "amount_cents": 1_000_001,
            "front_image_token": "simulated-front",
            "back_image_token": "simulated-back",
        },
    )
    assert held.status_code == 201, held.text
    assert held.json()["status"] == "pending_review"
    assert client.get(f"/v1/accounts/{account}", headers=headers).json()["balance_cents"] == before + 15_000


def test_roles_audit_profile_devices_and_outage(stack):
    client, store = stack
    support = sign_in(client, "sam.okonkwo@example.test", "SecureBank#Ops1", "550192", "sam-device-1")
    blocked = client.post(
        "/v1/transfers",
        headers={**auth(support["access_token"]), "Idempotency-Key": "support-transfer"},
        json={
            "from_account_id": account_id("jordan-checking"),
            "to_account_id": account_id("jordan-savings"),
            "amount_cents": 100,
            "memo": "support",
        },
    )
    assert blocked.status_code == 403
    visible = client.get("/v1/accounts", headers=auth(support["access_token"]), params={"user_id": user_id("jordan")})
    assert visible.status_code == 200
    assert len(visible.json()["items"]) == 2

    customer = sign_in(client, "jordan.hale@example.test", "SecureBank#Demo1", "482913", "jordan-device-6")
    audit_denied = client.get("/v1/audit/events", headers=auth(customer["access_token"]))
    assert audit_denied.status_code == 403
    auditor = sign_in(client, "avery.chen@example.test", "SecureBank#Audit1", "771264", "avery-device-1")
    audit_ok = client.get("/v1/audit/events", headers=auth(auditor["access_token"]))
    assert audit_ok.status_code == 200, audit_ok.text
    actions = {item["action"] for item in audit_ok.json()["items"]}
    assert "seed.completed" in actions
    assert "auth.login_succeeded" in actions

    updated = client.patch(
        "/v1/profile",
        headers=auth(customer["access_token"]),
        json={"phone": "+1-555-0111"},
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["phone"] == "+1-555-0111"
    devices = client.get("/v1/auth/devices", headers=auth(customer["access_token"]))
    assert devices.status_code == 200
    assert any(item["current"] for item in devices.json()["items"])
    notes = client.get("/v1/notifications", headers=auth(customer["access_token"]))
    assert notes.status_code == 200
    foreign_notice = stable_id("notice:priya:Welcome to SecureBank")
    missing = client.post(f"/v1/notifications/{foreign_notice}/read", headers=auth(customer["access_token"]))
    assert missing.status_code == 404

    store.set("maintenance:transfers", "on")
    outage = client.post(
        "/v1/transfers",
        headers={**auth(customer["access_token"]), "Idempotency-Key": "during-outage"},
        json={
            "from_account_id": account_id("jordan-checking"),
            "to_account_id": account_id("jordan-savings"),
            "amount_cents": 500,
            "memo": "during outage",
        },
    )
    assert outage.status_code == 503
    assert outage.json()["error"]["code"] == "TRANSFERS_UNAVAILABLE"
    assert client.get("/internal/v1/ledger").status_code == 404
    assert client.get("/health").status_code == 200
    assert client.get("/openapi.json").status_code == 200
    root = client.get("/")
    assert root.status_code == 200
    assert root.json()["service"] == "gateway"
    page = client.get("/", headers={"Accept": "text/html"})
    assert page.status_code == 200
    assert "API documentation" in page.text
    assert "Mobile app" in page.text


def test_login_rate_limit(tmp_path):
    clear_transports()
    apps, _store = build_stack(tmp_path, login_rate_limit=3)
    with TestClient(apps["auth"]) as client:
        statuses = []
        for _ in range(4):
            response = client.post(
                "/v1/auth/login",
                json={
                    "email": "jordan.hale@example.test",
                    "password": "wrong-password-1",
                    "device_name": "Pytest Device",
                    "platform": "web",
                    "fingerprint": "rate-limit-device",
                },
            )
            statuses.append(response.status_code)
        assert statuses[-1] == 429
        assert response.json()["error"]["code"] == "RATE_LIMITED"
    clear_transports()
