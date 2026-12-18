"""DORA calculations for a release window.

Definitions used by the dashboard:
- Deployment frequency: successful production deployments per week.
- Lead time: median hours from committed_at to deployed_at for those successes.
- Change failure rate: failed production deployments / all production deployments.
- Recovery time: median minutes from failed_at to recovered_at.

Local and non-production records are excluded. Callers must label simulated history.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone


def parse_time(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def median(values: list[float]) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return round(ordered[middle], 2)
    return round((ordered[middle - 1] + ordered[middle]) / 2, 2)


def compute_dora(releases: list[dict], now: datetime | None = None, window_days: int = 30) -> dict:
    moment = now or datetime.now(timezone.utc)
    start = moment - timedelta(days=window_days)
    production = []
    for release in releases:
        if release.get("environment") != "production":
            continue
        deployed = parse_time(release["deployed_at"])
        if deployed >= start and deployed <= moment:
            production.append(release)
    successes = [item for item in production if item.get("status") == "succeeded"]
    failures = [item for item in production if item.get("status") == "failed"]
    lead_hours = [
        (parse_time(item["deployed_at"]) - parse_time(item["committed_at"])).total_seconds() / 3600
        for item in successes
        if item.get("committed_at") and item.get("deployed_at")
    ]
    recovery_minutes = []
    for item in failures:
        if item.get("failed_at") and item.get("recovered_at"):
            delta = parse_time(item["recovered_at"]) - parse_time(item["failed_at"])
            recovery_minutes.append(delta.total_seconds() / 60)
    weeks = window_days / 7
    return {
        "window_days": window_days,
        "deployment_frequency_per_week": round(len(successes) / weeks, 2) if weeks else 0,
        "lead_time_hours_median": median(lead_hours),
        "change_failure_rate": round(len(failures) / len(production), 3) if production else 0,
        "recovery_time_minutes_median": median(recovery_minutes),
        "production_deployments": len(production),
        "failed_production_deployments": len(failures),
        "includes_simulation": any(item.get("origin") == "simulation" for item in production),
        "definitions": {
            "deployment_frequency_per_week": "Successful production deployments divided by weeks in the window.",
            "lead_time_hours_median": "Median hours from committed_at to deployed_at for successful production deployments.",
            "change_failure_rate": "Failed production deployments divided by all production deployments in the window.",
            "recovery_time_minutes_median": "Median minutes from failed_at to recovered_at.",
        },
    }
