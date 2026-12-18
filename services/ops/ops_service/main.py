"""Local operations API and dashboard.

GitLab and AWS data are included only when credentials are configured.
The shipped history is labeled simulation and is not a record of a real bank.
"""

from __future__ import annotations

import hmac
import json
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, HTMLResponse
from sqlalchemy.orm import DeclarativeBase

from ops_service.dora import compute_dora
from securebank_common.bootstrap import assert_runtime_safety, attach_state, build_lifespan
from securebank_common.config import Settings
from securebank_common.errors import APIError
from securebank_common.http import async_client_for, request_json
from securebank_common.runtime import install_common

ROOT = Path(__file__).resolve().parents[3]
SEED_PATH = ROOT / "ops" / "seed" / "platform_state.json"
DASHBOARD = ROOT / "dashboard"


class Base(DeclarativeBase):
    pass


def utcnow() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def load_state(path: Path) -> dict:
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(SEED_PATH.read_text(encoding="utf-8"), encoding="utf-8")
    return json.loads(path.read_text(encoding="utf-8"))


def save_state(path: Path, state: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, indent=2), encoding="utf-8")


def require_ops(request: Request) -> None:
    provided = request.headers.get("x-ops-token", "")
    expected = request.app.state.settings.ops_api_token
    if not provided or not hmac.compare_digest(provided, expected):
        raise APIError(401, "OPS_AUTH_REQUIRED", "Ops token is required")


async def probe(settings: Settings) -> list[dict]:
    targets = [
        ("gateway", settings.gateway_url),
        ("auth", settings.auth_url),
        ("accounts", settings.accounts_url),
        ("transactions", settings.transactions_url),
        ("transfers", settings.transfers_url),
        ("notifications", settings.notifications_url),
        ("audit", settings.audit_url),
    ]
    results = []
    for name, base_url in targets:
        try:
            async with async_client_for(base_url, timeout=2.0) as client:
                response = await client.get("/health")
            status = "up" if response.status_code == 200 else "down"
        except httpx.HTTPError:
            status = "down"
        results.append({"name": name, "status": status})
    return results


async def audit_preview(settings: Settings) -> list[dict]:
    try:
        body = await request_json(
            "GET",
            settings.audit_url,
            "/internal/v1/events?limit=8",
            settings.internal_service_token,
            dependency="audit",
        )
        return body.get("items", [])
    except Exception:
        return []


def local_scan() -> dict | None:
    report = ROOT / "artifacts" / "security" / "report.json"
    if not report.exists():
        return None
    return json.loads(report.read_text(encoding="utf-8"))


def create_app(settings: Settings | None = None, redis_store=None) -> FastAPI:
    settings = settings or Settings(service_name="ops")
    assert_runtime_safety(settings)
    app = FastAPI(
        title="SecureBank Operations",
        version="1.0.0",
        description="Local operations dashboard. Simulated delivery history is labeled and is not evidence of a production rollout.",
        lifespan=build_lifespan(None),
    )
    attach_state(app, settings, redis_store=redis_store, base=Base)
    install_common(app, settings, include_root=False)
    state_path = Path(settings.ops_state_path)
    if not state_path.is_absolute():
        state_path = ROOT / state_path

    @app.get("/api/snapshot", tags=["dashboard"])
    async def snapshot():
        state = load_state(state_path)
        mode = "gitlab" if settings.gitlab_token and settings.gitlab_api_url else "simulation"
        return {
            "mode": mode,
            "mode_label": (
                "GitLab credentials are configured. Live pipeline calls are attempted alongside the labeled simulation history."
                if mode == "gitlab"
                else "Simulation mode. Delivery history is sample data. Service health is live when the local stack is running."
            ),
            "generated_at": utcnow(),
            "services": await probe(settings),
            "maintenance": {"transfers": app.state.redis.get("maintenance:transfers") == "on"},
            "dora": compute_dora(state.get("releases", [])),
            "pipelines": state.get("pipelines", []),
            "releases": state.get("releases", []),
            "mobile_versions": state.get("mobile_versions", []),
            "security_findings": state.get("security_findings", []),
            "local_security_scan": local_scan(),
            "approvals": state.get("approvals", []),
            "infrastructure": state.get("infrastructure", []),
            "incidents": state.get("incidents", []),
            "audit_events": await audit_preview(settings),
            "local_events": state.get("local_events", []),
        }

    @app.post("/api/simulation/incident", tags=["simulation"])
    async def incident(request: Request):
        require_ops(request)
        body = await request.json()
        summary = str(body.get("summary") or "Transfer processing paused for a local exercise").strip()[:200]
        state = load_state(state_path)
        item = {
            "id": f"inc-{uuid4().hex[:8]}",
            "summary": summary,
            "severity": "high",
            "status": "open",
            "service": "transfers",
            "opened_at": utcnow(),
            "origin": "local",
            "resolution": None,
        }
        state.setdefault("incidents", []).insert(0, item)
        state.setdefault("local_events", []).insert(0, {"at": item["opened_at"], "action": "incident.opened", "id": item["id"]})
        save_state(state_path, state)
        request.app.state.redis.set("maintenance:transfers", "on")
        return {"incident": item, "effect": "local-only", "transfers": "unavailable"}

    @app.post("/api/simulation/rollback", tags=["simulation"])
    async def rollback(request: Request):
        require_ops(request)
        state = load_state(state_path)
        now = utcnow()
        for item in state.get("incidents", []):
            if item.get("status") == "open":
                item["status"] = "resolved"
                item["recovered_at"] = now
                item["resolution"] = "Local rollback cleared the transfer maintenance switch."
        state.setdefault("releases", []).insert(
            0,
            {
                "id": f"rel-local-{uuid4().hex[:8]}",
                "service": "transfers",
                "version": "local-rollback",
                "environment": "local",
                "status": "succeeded",
                "committed_at": now,
                "deployed_at": now,
                "origin": "local",
                "note": "Cleared the local maintenance switch. No AWS or mobile-store release was changed.",
            },
        )
        state.setdefault("local_events", []).insert(0, {"at": now, "action": "rollback.completed"})
        save_state(state_path, state)
        request.app.state.redis.delete("maintenance:transfers")
        return {"status": "rolled_back", "effect": "local-only", "transfers": "available"}

    @app.post("/api/simulation/deploy", tags=["simulation"])
    async def deploy(request: Request):
        require_ops(request)
        body = {}
        if request.headers.get("content-length") not in (None, "0"):
            body = await request.json()
        state = load_state(state_path)
        now = utcnow()
        item = {
            "id": f"rel-local-{uuid4().hex[:8]}",
            "service": str(body.get("service") or "platform")[:40],
            "version": str(body.get("version") or "local")[:40],
            "environment": "local",
            "status": "succeeded",
            "committed_at": now,
            "deployed_at": now,
            "origin": "local",
            "note": "Local compose deployment. Not an AWS or mobile-store release.",
        }
        state.setdefault("releases", []).insert(0, item)
        save_state(state_path, state)
        return {"release": item, "effect": "local-only"}

    @app.post("/api/simulation/approvals/{approval_id}", tags=["simulation"])
    async def decide(approval_id: str, request: Request):
        require_ops(request)
        body = await request.json()
        decision = body.get("decision")
        if decision not in {"approved", "rejected"}:
            raise APIError(422, "VALIDATION_ERROR", "Decision must be approved or rejected")
        state = load_state(state_path)
        match = next((item for item in state.get("approvals", []) if item["id"] == approval_id), None)
        if match is None:
            raise APIError(404, "APPROVAL_NOT_FOUND", "Approval not found")
        match["status"] = decision
        match["decided_at"] = utcnow()
        match["decided_by"] = "local-operator"
        match["effect"] = "local-only"
        save_state(state_path, state)
        return {"approval": match, "note": "This does not approve a GitLab environment or a store release."}

    @app.get("/", include_in_schema=False)
    def dashboard_index():
        token = settings.ops_api_token if settings.environment in {"local", "test"} else ""
        html = (DASHBOARD / "index.html").read_text(encoding="utf-8")
        html = html.replace("__OPS_TOKEN__", token)
        return HTMLResponse(html)

    @app.get("/styles.css", include_in_schema=False)
    def styles():
        return FileResponse(DASHBOARD / "styles.css", media_type="text/css")

    @app.get("/app.js", include_in_schema=False)
    def script():
        return FileResponse(DASHBOARD / "app.js", media_type="application/javascript")

    return app


app = create_app()
