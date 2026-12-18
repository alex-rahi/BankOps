"""Internal HTTP client. Tests can register in-process ASGI transports."""

from __future__ import annotations

import httpx

from securebank_common.context import current_correlation_id
from securebank_common.errors import APIError

_transports: dict[str, httpx.BaseTransport] = {}


def register_transport(base_url: str, transport: httpx.BaseTransport) -> None:
    _transports[base_url.rstrip("/")] = transport


def clear_transports() -> None:
    _transports.clear()


def service_headers(token: str, correlation: str | None = None, extra: dict | None = None) -> dict:
    headers = {
        "X-Service-Token": token,
        "X-Correlation-ID": correlation or current_correlation_id(),
        "Accept": "application/json",
    }
    if extra:
        headers.update(extra)
    return headers


def async_client_for(base_url: str, timeout: float = 10.0) -> httpx.AsyncClient:
    key = base_url.rstrip("/")
    kwargs: dict = {"base_url": key, "timeout": timeout}
    transport = _transports.get(key)
    if transport is not None:
        kwargs["transport"] = transport
    return httpx.AsyncClient(**kwargs)


async def request_json(
    method: str,
    base_url: str,
    path: str,
    service_token: str,
    json_body: dict | None = None,
    extra_headers: dict | None = None,
    dependency: str = "service",
) -> dict:
    headers = service_headers(service_token, extra=extra_headers)
    try:
        async with async_client_for(base_url) as client:
            response = await client.request(method, path, json=json_body, headers=headers)
    except httpx.HTTPError as exc:
        raise APIError(
            503,
            "DEPENDENCY_UNAVAILABLE",
            "A required service is unavailable",
            {"dependency": dependency},
        ) from exc
    return parse_response(response)


def client_for(base_url: str, timeout: float = 10.0) -> httpx.Client:
    key = base_url.rstrip("/")
    kwargs: dict = {"base_url": key, "timeout": timeout}
    transport = _transports.get(key)
    if transport is not None:
        kwargs["transport"] = transport
    return httpx.Client(**kwargs)


def parse_response(response: httpx.Response) -> dict:
    if response.status_code < 400:
        if response.content:
            return response.json()
        return {}
    try:
        body = response.json()
        error = body.get("error", {})
        raise APIError(
            response.status_code,
            error.get("code", "UPSTREAM_ERROR"),
            error.get("message", "Upstream service rejected the request"),
            error.get("details") or {},
        )
    except APIError:
        raise
    except Exception as exc:
        raise APIError(502, "UPSTREAM_ERROR", "Upstream service returned an invalid error") from exc
