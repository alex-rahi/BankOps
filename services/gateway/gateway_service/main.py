"""Single public API for the mobile client. Internal service routes are not exposed."""

from __future__ import annotations

import json

import httpx
from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse

from securebank_common.bootstrap import assert_runtime_safety, attach_state, build_lifespan, get_principal, require_idempotency_key
from securebank_common.config import Settings
from securebank_common.context import current_correlation_id
from securebank_common.errors import APIError
from securebank_common.http import async_client_for
from securebank_common.runtime import install_common

# Gateway has no tables. A private metadata keeps bootstrap uniform.
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


def _seed(_app) -> None:
    return None


async def forward(request: Request, base_url: str, path: str, body: dict | None = None, dependency: str = "service") -> Response:
    headers = {"Accept": "application/json", "X-Correlation-ID": current_correlation_id() or request.headers.get("x-correlation-id", "")}
    authorization = request.headers.get("authorization")
    if authorization:
        headers["Authorization"] = authorization
    idempotency = request.headers.get("idempotency-key")
    if idempotency:
        headers["Idempotency-Key"] = idempotency
    try:
        kwargs = {"headers": headers}
        if body is not None:
            kwargs["json"] = body
        async with async_client_for(base_url) as client:
            response = await client.request(request.method, path, **kwargs)
    except httpx.HTTPError as exc:
        raise APIError(503, "DEPENDENCY_UNAVAILABLE", "A required service is unavailable", {"dependency": dependency}) from exc
    media = "application/json"
    return Response(content=response.content, status_code=response.status_code, media_type=media)


def create_app(settings: Settings | None = None, redis_store=None) -> FastAPI:
    settings = settings or Settings(service_name="gateway")
    assert_runtime_safety(settings)
    app = FastAPI(
        title="SecureBank API Gateway",
        version="1.0.0",
        description=(
            "Public API for the SecureBank mobile demo. "
            "All balances, customers, and transfers are synthetic. This is not a licensed bank."
        ),
        lifespan=build_lifespan(_seed),
    )
    attach_state(app, settings, redis_store=redis_store, base=Base)

    def downstream_ready() -> dict:
        checks = {}
        targets = {
            "auth": settings.auth_url,
            "accounts": settings.accounts_url,
            "transactions": settings.transactions_url,
            "transfers": settings.transfers_url,
            "notifications": settings.notifications_url,
            "audit": settings.audit_url,
        }
        for name, base_url in targets.items():
            try:
                response = httpx.get(f"{base_url.rstrip('/')}/health", timeout=2.0)
                checks[name] = "ok" if response.status_code == 200 else "failed"
            except httpx.HTTPError:
                checks[name] = "failed"
        return checks

    install_common(app, settings, ready_checks=downstream_ready)

    @app.get("/v1/overview", tags=["mobile"])
    async def overview(request: Request):
        principal = get_principal(request)
        accounts = await _json(request, settings.accounts_url, "/v1/accounts", "accounts")
        transactions = await _json(request, settings.transactions_url, "/v1/transactions?limit=8", "transactions")
        notifications = await _json(request, settings.notifications_url, "/v1/notifications", "notifications")
        items = accounts.get("items", [])
        return {
            "customer_name": principal.name,
            "role": principal.role,
            "total_balance_cents": sum(item["balance_cents"] for item in items),
            "accounts": items,
            "recent_transactions": transactions.get("items", []),
            "unread_notifications": notifications.get("unread", 0),
            "simulation": True,
        }

    @app.post("/v1/auth/login", tags=["auth"])
    async def login(request: Request):
        return await forward(request, settings.auth_url, "/v1/auth/login", await request.json(), "auth")

    @app.post("/v1/auth/mfa/verify", tags=["auth"])
    async def mfa(request: Request):
        return await forward(request, settings.auth_url, "/v1/auth/mfa/verify", await request.json(), "auth")

    @app.post("/v1/auth/refresh", tags=["auth"])
    async def refresh(request: Request):
        return await forward(request, settings.auth_url, "/v1/auth/refresh", await request.json(), "auth")

    @app.post("/v1/auth/logout", tags=["auth"])
    async def logout(request: Request):
        get_principal(request)
        payload = await request.json() if request.headers.get("content-length") not in (None, "0") else {}
        return await forward(request, settings.auth_url, "/v1/auth/logout", payload, "auth")

    @app.get("/v1/auth/session", tags=["auth"])
    async def session(request: Request):
        get_principal(request)
        return await forward(request, settings.auth_url, "/v1/auth/session", None, "auth")

    @app.get("/v1/auth/devices", tags=["devices"])
    async def devices(request: Request):
        get_principal(request)
        return await forward(request, settings.auth_url, "/v1/auth/devices", None, "auth")

    @app.delete("/v1/auth/devices/{device_id}", tags=["devices"])
    async def delete_device(device_id: str, request: Request):
        get_principal(request)
        return await forward(request, settings.auth_url, f"/v1/auth/devices/{device_id}", None, "auth")

    @app.post("/v1/auth/password", tags=["auth"])
    async def password(request: Request):
        get_principal(request)
        return await forward(request, settings.auth_url, "/v1/auth/password", await request.json(), "auth")

    @app.get("/v1/accounts", tags=["accounts"])
    async def accounts(request: Request):
        get_principal(request)
        query = f"/v1/accounts?{request.url.query}" if request.url.query else "/v1/accounts"
        return await forward(request, settings.accounts_url, query, None, "accounts")

    @app.get("/v1/accounts/{account_id}", tags=["accounts"])
    async def account(account_id: str, request: Request):
        get_principal(request)
        return await forward(request, settings.accounts_url, f"/v1/accounts/{account_id}", None, "accounts")

    @app.get("/v1/profile", tags=["profile"])
    async def profile(request: Request):
        get_principal(request)
        return await forward(request, settings.accounts_url, "/v1/profile", None, "profile")

    @app.patch("/v1/profile", tags=["profile"])
    async def patch_profile(request: Request):
        get_principal(request)
        return await forward(request, settings.accounts_url, "/v1/profile", await request.json(), "profile")

    @app.get("/v1/transactions", tags=["transactions"])
    async def transactions(request: Request):
        get_principal(request)
        suffix = f"?{request.url.query}" if request.url.query else ""
        return await forward(request, settings.transactions_url, f"/v1/transactions{suffix}", None, "transactions")

    @app.get("/v1/transactions/{transaction_id}", tags=["transactions"])
    async def transaction(transaction_id: str, request: Request):
        get_principal(request)
        return await forward(request, settings.transactions_url, f"/v1/transactions/{transaction_id}", None, "transactions")

    @app.post("/v1/deposits", tags=["deposits"])
    async def deposits(request: Request):
        get_principal(request)
        require_idempotency_key(request)
        return await forward(request, settings.transactions_url, "/v1/deposits", await request.json(), "transactions")

    @app.post("/v1/transfers", tags=["transfers"])
    async def transfers(request: Request):
        principal = get_principal(request)
        if request.app.state.redis.get("maintenance:transfers") == "on":
            raise APIError(503, "TRANSFERS_UNAVAILABLE", "Transfers are temporarily unavailable")
        require_idempotency_key(request)
        return await forward(request, settings.transfers_url, "/v1/transfers", await request.json(), "transfers")

    @app.get("/v1/transfers", tags=["transfers"])
    async def list_transfers(request: Request):
        get_principal(request)
        return await forward(request, settings.transfers_url, "/v1/transfers", None, "transfers")

    @app.get("/v1/notifications", tags=["notifications"])
    async def notifications(request: Request):
        get_principal(request)
        suffix = f"?{request.url.query}" if request.url.query else ""
        return await forward(request, settings.notifications_url, f"/v1/notifications{suffix}", None, "notifications")

    @app.post("/v1/notifications/{notification_id}/read", tags=["notifications"])
    async def read_notification(notification_id: str, request: Request):
        get_principal(request)
        return await forward(
            request,
            settings.notifications_url,
            f"/v1/notifications/{notification_id}/read",
            {},
            "notifications",
        )

    @app.post("/v1/notifications/read-all", tags=["notifications"])
    async def read_all(request: Request):
        get_principal(request)
        return await forward(request, settings.notifications_url, "/v1/notifications/read-all", {}, "notifications")

    @app.get("/v1/audit/events", tags=["audit"])
    async def audit_events(request: Request):
        get_principal(request)
        suffix = f"?{request.url.query}" if request.url.query else ""
        return await forward(request, settings.audit_url, f"/v1/audit/events{suffix}", None, "audit")

    @app.api_route("/internal/{path:path}", methods=["GET", "POST", "DELETE"], include_in_schema=False)
    async def block_internal(path: str):
        return JSONResponse(status_code=404, content={"error": {"code": "NOT_FOUND", "message": "Not found", "correlation_id": "", "details": {}}})

    return app


async def _json(request: Request, base_url: str, path: str, dependency: str) -> dict:
    response = await forward(request, base_url, path, None, dependency)
    if response.status_code >= 400:
        try:
            body = json.loads(response.body)
            error = body.get("error", {})
            raise APIError(response.status_code, error.get("code", "UPSTREAM_ERROR"), error.get("message", "Request failed"))
        except APIError:
            raise
        except Exception as exc:
            raise APIError(502, "UPSTREAM_ERROR", "Upstream service returned an invalid response", {"dependency": dependency}) from exc
    return json.loads(response.body)


app = create_app()
