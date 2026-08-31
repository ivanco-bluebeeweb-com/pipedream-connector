"""Connection lifecycle: connect (OAuth client_credentials exchange + verify),
list, disconnect, and shared connection resolution helpers."""
from __future__ import annotations

import json
import time
import uuid

from imperal_sdk import ActionResult

import pipedream_client as pc
from app import chat
from schemas import (
    ConnectPipedreamParams, ConnectPipedreamResult, ConnectionIdParams,
    ConnectionList, ConnectionRecord, GenericResult,
)

_SECRET = "pipedream_connections"


def _mask(client_id: str) -> str:
    return client_id[:4] + "…" + client_id[-4:] if len(client_id) > 10 else "***"


async def _load_connections(ctx) -> list[dict]:
    raw = await ctx.secrets.get(_SECRET)
    if not raw:
        return []
    try:
        data = json.loads(raw)
    except (TypeError, ValueError):
        return []
    return data if isinstance(data, list) else []


async def _save_connections(ctx, conns: list[dict]) -> None:
    await ctx.secrets.set(_SECRET, json.dumps(conns))


async def resolve_connection(ctx, connection_id: str = "") -> dict | None:
    conns = await _load_connections(ctx)
    if not conns:
        return None
    if connection_id:
        return next((c for c in conns if c.get("id") == connection_id), None)
    return conns[0]


async def resolve_or_error(ctx, connection_id: str = ""):
    conn = await resolve_connection(ctx, connection_id)
    if not conn:
        return None, ActionResult.error(
            pc.PD_NO_CONNECTION,
            "No Pipedream connection saved (or unknown connection_id) — run connect_pipedream first.",
        )
    return conn, None


def project_or_error(conn: dict, project_id: str = ""):
    pid = project_id or conn.get("project_id") or ""
    if not pid:
        return None, ActionResult.error(
            pc.PD_NO_PROJECT,
            "This function needs a Pipedream project id (proj_...). Re-run connect_pipedream with project_id, or pass project_id explicitly.",
        )
    return pid, None


@chat.function(
    "connect_pipedream",
    "Connect a Pipedream workspace by saving an OAuth client_id/client_secret (Account Settings > OAuth Clients), after exchanging them for a token and listing workflows to verify. Optional project_id + environment enable the Connect surface.",
    action_type="write",
    chain_callable=True,
    data_model=ConnectPipedreamResult,
    event="pipedream-connector.connection.created",
    effects=["pipedream.connection.created"],
)
async def connect_pipedream(ctx, params: ConnectPipedreamParams) -> ActionResult:
    """Verify an OAuth client pair (token exchange + list one workflow), then save the connection."""
    try:
        token = await pc.exchange_token(params.client_id.strip(), params.client_secret.strip())
        probe_conn = {
            "id": "probe",
            "client_id": params.client_id.strip(),
            "client_secret": params.client_secret.strip(),
            "environment": params.environment or "development",
        }
        pc.CACHE.put("probe", token)
        workflows = await pc.request(probe_conn, "GET", "/workflows", params={"limit": 1})
    except pc.PipedreamError as exc:
        pc.CACHE.drop("probe")
        return ActionResult.error(exc.code, f"Connection NOT saved: {exc.message}")
    finally:
        pc.CACHE.drop("probe")

    conns = await _load_connections(ctx)
    label = (params.label or "Pipedream workspace").strip()
    if any(c.get("client_id") == params.client_id.strip() for c in conns):
        return ActionResult.error(pc.PD_VALIDATION, f"A connection with this client_id already exists (label '{label}').")
    record = {
        "id": f"pd_{uuid.uuid4().hex[:12]}",
        "label": label,
        "client_id": params.client_id.strip(),
        "client_secret": params.client_secret.strip(),
        "project_id": (params.project_id or "").strip(),
        "environment": params.environment if params.environment in ("development", "production") else "development",
        "connected_at": int(time.time()),
    }
    conns.append(record)
    await _save_connections(ctx, conns)
    wf_count = 0
    if isinstance(workflows, list):
        wf_count = len(workflows)
    elif isinstance(workflows, dict):
        wf_count = len(workflows.get("data") or workflows.get("workflows") or [])
    return ActionResult.success(ConnectPipedreamResult(
        connected=True,
        connection_id=record["id"],
        label=label,
        environment=record["environment"],
        project_id=record["project_id"],
        workflows_seen=wf_count,
    ), summary="Pipedream connected.")


@chat.function(
    "list_connections",
    "List the connected Pipedream workspaces — label, masked client_id, project/environment. Never exposes secrets.",
    action_type="read",
    chain_callable=True,
    data_model=ConnectionList,
)
async def list_connections(ctx, params: ConnectionIdParams) -> ActionResult:
    """List saved Pipedream connections (masked client ids; secrets never shown)."""
    conns = await _load_connections(ctx)
    records = [
        ConnectionRecord(
            id=c["id"], label=c.get("label", ""),
            client_id_masked=_mask(c.get("client_id", "")),
            project_id=c.get("project_id", ""), environment=c.get("environment", "development"),
        )
        for c in conns
    ]
    return ActionResult.success(ConnectionList(connections=records, count=len(records)), summary="Connections listed.")


@chat.function(
    "disconnect_pipedream",
    "Disconnect a Pipedream workspace: deletes the saved client_id/client_secret from Imperal. Nothing in Pipedream itself is changed.",
    action_type="destructive",
    chain_callable=True,
    event="pipedream-connector.connection.deleted",
    effects=["pipedream.connection.deleted"],
    data_model=GenericResult,
)
async def disconnect_pipedream(ctx, params: ConnectionIdParams) -> ActionResult:
    """Delete a saved Pipedream connection; nothing in Pipedream itself changes."""
    conns = await _load_connections(ctx)
    conn = await resolve_connection(ctx, params.connection_id)
    if not conn:
        return ActionResult.error(pc.PD_NO_CONNECTION, "No such Pipedream connection.")
    remaining = [c for c in conns if c.get("id") != conn["id"]]
    await _save_connections(ctx, remaining)
    pc.CACHE.drop(conn["id"])
    return ActionResult.success(GenericResult(ok=True, id=conn["id"], detail={"disconnected": conn.get("label", "")}), summary="Pipedream disconnected.")
