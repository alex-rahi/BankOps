"""JSON logs. Token, password, and MFA fields are redacted."""

from __future__ import annotations

import json
import logging
import sys
from datetime import datetime, timezone

from securebank_common.context import current_correlation_id

REDACT_KEYS = {
    "password",
    "new_password",
    "current_password",
    "mfa_code",
    "code",
    "access_token",
    "refresh_token",
    "mfa_token",
    "authorization",
    "x-service-token",
    "jwt_secret",
    "internal_service_token",
}


class JsonFormatter(logging.Formatter):
    def __init__(self, service_name: str) -> None:
        super().__init__()
        self.service_name = service_name

    def format(self, record: logging.LogRecord) -> str:
        payload: dict = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "service": self.service_name,
            "message": record.getMessage(),
            "logger": record.name,
            "correlation_id": current_correlation_id(),
        }
        if hasattr(record, "event"):
            payload["event"] = record.event
        for key in ("method", "path", "status", "duration_ms", "actor_id"):
            if hasattr(record, key):
                payload[key] = getattr(record, key)
        if record.exc_info:
            payload["error_type"] = record.exc_info[0].__name__ if record.exc_info[0] else "Exception"
        return json.dumps(payload, default=str)


def configure_logging(service_name: str, level: str = "INFO") -> logging.Logger:
    logger = logging.getLogger(f"securebank.{service_name}")
    logger.setLevel(level.upper())
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(JsonFormatter(service_name))
        logger.addHandler(handler)
    logger.propagate = False
    return logger


def redact(value):
    if isinstance(value, dict):
        cleaned = {}
        for key, item in value.items():
            if str(key).lower() in REDACT_KEYS:
                cleaned[key] = "[redacted]"
            else:
                cleaned[key] = redact(item)
        return cleaned
    if isinstance(value, list):
        return [redact(item) for item in value]
    return value
