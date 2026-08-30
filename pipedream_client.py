"""Pipedream API client: OAuth client-credentials with token caching, 401 refresh-retry,
429/5xx retryable backoff (tasks #2356/#2359 patterns, same as Zscaler)."""
from __future__ import annotations

import asyncio
import random
import time
from typing import Any

import httpx

BASE = "https://api.pipedream.com/v1"
TOKEN_URL = f"{BASE}/oauth/token"

# App-declared structured error codes (V32)
PD_AUTH_FAILED = "PD_AUTH_FAILED"
PD_NOT_FOUND = "PD_NOT_FOUND"
PD_RATE_LIMITED = "PD_RATE_LIMITED"
PD_UPSTREAM = "PD_UPSTREAM"
PD_VALIDATION = "PD_VALIDATION"
PD_NO_CONNECTION = "PD_NO_CONNECTION"
PD_NO_PROJECT = "PD_NO_PROJECT"
PD_UNEXPECTED = "PD_UNEXPECTED"

_MAX_ATTEMPTS = 4
_TIMEOUT = httpx.Timeout(30.0, connect=10.0)


class PipedreamError(Exception):
    """Typed upstream failure; handlers convert it to ActionResult.error."""

    def __init__(self, code: str, message: str, status: int = 0) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status

    @property
    def payload(self) -> dict:
        return {"code": self.code, "message": self.message}


ClientFail = PipedreamError  # alias matching other connectors' handlers


def _err(code: str, message: str, status: int = 0) -> PipedreamError:
    return PipedreamError(code, message, status)


async def exchange_token(client_id: str, client_secret: str) -> dict:
    """POST /v1/oauth/token (client_credentials). Returns {access_token, expires_at}."""
    try:
        async with httpx.AsyncClient(timeout=_TIMEOUT) as http:
            resp = await http.post(
                TOKEN_URL,
                json={
                    "grant_type": "client_credentials",
                    "client_id": client_id,
                    "client_secret": client_secret,
                },
            )
    except httpx.HTTPError as exc:
        raise _err(PD_UPSTREAM, f"network error reaching Pipedream: {exc}") from exc
    if resp.status_code in (400, 401):
        raise _err(PD_AUTH_FAILED, "OAuth exchange failed: check client_id/client_secret", resp.status_code)
    if resp.status_code != 200:
        raise _err(PD_UPSTREAM, f"token endpoint returned HTTP {resp.status_code}", resp.status_code)
    body = resp.json()
    token = body.get("access_token")
    if not token:
        raise _err(PD_UNEXPECTED, "no access_token in token response")
    expires_in = int(body.get("expires_in", 3600))
    return {"access_token": token, "expires_at": time.time() + max(expires_in - 120, 60)}


class TokenCache:
    """Per-connection in-process token cache with expiry (task #2356)."""

    def __init__(self) -> None:
        self._tokens: dict[str, dict] = {}

    def get(self, conn_id: str) -> str | None:
        entry = self._tokens.get(conn_id)
        if entry and entry["expires_at"] > time.time():
            return entry["access_token"]
        return None

    def put(self, conn_id: str, token: dict) -> None:
        self._tokens[conn_id] = token

    def drop(self, conn_id: str) -> None:
        self._tokens.pop(conn_id, None)


CACHE = TokenCache()


async def ensure_token(conn: dict) -> str:
    """Return a valid access token for a saved connection dict, refreshing when needed."""
    conn_id = conn["id"]
    cached = CACHE.get(conn_id)
    if cached:
        return cached
    token = await exchange_token(conn["client_id"], conn["client_secret"])
    CACHE.put(conn_id, token)
    return token["access_token"]


def _code_for(status: int) -> str:
    if status == 401:
        return PD_AUTH_FAILED
    if status == 403:
        return PD_AUTH_FAILED
    if status == 404:
        return PD_NOT_FOUND
    if status == 429:
        return PD_RATE_LIMITED
    if status in (400, 422):
        return PD_VALIDATION
    return PD_UPSTREAM


def _message_from(body: Any, fallback: str) -> str:
    if isinstance(body, dict):
        for key in ("message", "error", "error_message"):
            val = body.get(key)
            if isinstance(val, str) and val:
                return val
        if isinstance(body.get("errors"), list) and body["errors"]:
            first = body["errors"][0]
            if isinstance(first, dict) and first.get("message"):
                return str(first["message"])
    return fallback


async def request(
    conn: dict,
    method: str,
    path: str,
    *,
    params: dict | None = None,
    json_body: Any = None,
    connect_surface: bool = False,
) -> Any:
    """Authenticated call against the v1 API (or the Connect surface when
    connect_surface=True -- path must then already start with /connect/{project_id}).

    Retry policy: 429 + 5xx retried with exponential backoff+jitter (bounded);
    a single 401 forces one token refresh and one retry, never more.
    """
    environment = conn.get("environment") or "development"
    attempt = 0
    refreshed = False
    while True:
        attempt += 1
        token = await ensure_token(conn)
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        }
        if connect_surface:
            headers["x-pd-environment"] = environment
        try:
            async with httpx.AsyncClient(timeout=_TIMEOUT) as http:
                resp = await http.request(
                    method,
                    f"{BASE}{path}",
                    headers=headers,
                    params={k: v for k, v in (params or {}).items() if v is not None} or None,
                    json=json_body,
                )
        except httpx.HTTPError as exc:
            if attempt < _MAX_ATTEMPTS:
                await asyncio.sleep(min(2 ** attempt, 8) + random.random())
                continue
            raise _err(PD_UPSTREAM, f"network error reaching Pipedream: {exc}") from exc

        status = resp.status_code
        if status == 401 and not refreshed:
            refreshed = True
            CACHE.drop(conn["id"])
            continue
        if status == 429 or status >= 500:
            if attempt < _MAX_ATTEMPTS:
                retry_after = resp.headers.get("retry-after")
                try:
                    delay = float(retry_after) if retry_after else min(2 ** attempt, 8)
                except ValueError:
                    delay = min(2 ** attempt, 8)
                await asyncio.sleep(delay + random.random())
                continue
            raise _err(_code_for(status), f"Pipedream rate-limited/failed after {_MAX_ATTEMPTS} attempts (HTTP {status})", status)
        if status >= 400:
            try:
                body = resp.json()
            except ValueError:
                body = None
            raise _err(_code_for(status), _message_from(body, f"Pipedream returned HTTP {status}"), status)
        if status == 204 or not resp.content:
            return {"ok": True}
        try:
            return resp.json()
        except ValueError as exc:
            raise _err(PD_UNEXPECTED, "Pipedream returned non-JSON success body", status) from exc
