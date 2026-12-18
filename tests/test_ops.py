from datetime import datetime, timezone

from fastapi.testclient import TestClient

from ops_service.dora import compute_dora
from ops_service.main import create_app
from securebank_common.config import Settings
from securebank_common.redis_client import MemoryRedis


def test_dora_excludes_local_and_uses_documented_definitions():
    releases = [
        {
            "environment": "production",
            "status": "succeeded",
            "committed_at": "2026-12-01T00:00:00Z",
            "deployed_at": "2026-12-01T04:00:00Z",
            "origin": "simulation",
        },
        {
            "environment": "production",
            "status": "failed",
            "committed_at": "2026-12-02T00:00:00Z",
            "deployed_at": "2026-12-02T02:00:00Z",
            "failed_at": "2026-12-02T02:00:00Z",
            "recovered_at": "2026-12-02T02:30:00Z",
            "origin": "simulation",
        },
        {
            "environment": "local",
            "status": "succeeded",
            "committed_at": "2026-12-03T00:00:00Z",
            "deployed_at": "2026-12-03T01:00:00Z",
            "origin": "local",
        },
    ]
    result = compute_dora(releases, now=datetime(2026, 12, 18, tzinfo=timezone.utc))
    assert result["production_deployments"] == 2
    assert result["failed_production_deployments"] == 1
    assert result["change_failure_rate"] == 0.5
    assert result["lead_time_hours_median"] == 4
    assert result["recovery_time_minutes_median"] == 30
    assert result["includes_simulation"] is True


def test_local_incident_and_rollback(tmp_path):
    store = MemoryRedis()
    settings = Settings(
        service_name="ops",
        environment="test",
        demo_mode=True,
        database_url=f"sqlite:///{tmp_path / 'ops.db'}",
        redis_url="memory",
        ops_state_path=str(tmp_path / "state.json"),
        ops_api_token="ops-test-token",
        jwt_secret="test-secret-value-not-production",
        internal_service_token="test-internal-token-value",
        bcrypt_rounds=4,
    )
    app = create_app(settings=settings, redis_store=store)
    with TestClient(app) as client:
        denied = client.post("/api/simulation/incident", json={"summary": "no token"})
        assert denied.status_code == 401
        opened = client.post(
            "/api/simulation/incident",
            headers={"X-Ops-Token": "ops-test-token"},
            json={"summary": "pause transfers"},
        )
        assert opened.status_code == 200, opened.text
        assert opened.json()["effect"] == "local-only"
        assert store.get("maintenance:transfers") == "on"
        second = client.post(
            "/api/simulation/incident",
            headers={"X-Ops-Token": "ops-test-token"},
            json={"summary": "second pause"},
        )
        assert second.status_code == 200
        snapshot = client.get("/api/snapshot")
        assert snapshot.status_code == 200
        body = snapshot.json()
        assert body["mode"] == "simulation"
        assert body["maintenance"]["transfers"] is True
        assert body["dora"]["production_deployments"] >= 1
        page = client.get("/")
        assert page.status_code == 200
        assert "Simulation mode" in page.text or "SecureBank" in page.text
        rolled = client.post("/api/simulation/rollback", headers={"X-Ops-Token": "ops-test-token"})
        assert rolled.status_code == 200
        assert store.get("maintenance:transfers") is None
        after = client.get("/api/snapshot").json()
        assert after["maintenance"]["transfers"] is False
        assert all(item["status"] != "open" for item in after["incidents"])
