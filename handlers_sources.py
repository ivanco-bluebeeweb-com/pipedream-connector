"""Event source tools (REST API v1): source CRUD + source events."""
from __future__ import annotations

from imperal_sdk import ActionResult

import pipedream_client as pc
from app import chat
from handlers_connection import resolve_or_error
from schemas import (
    CreateSourceParams, DeleteResult, EventList, EventRecord,
    ListSourceEventsParams, ListSourcesParams, SourceIdParams,
    SourceList, SourceRecord, UpdateSourceParams,
)


def _src(raw: dict) -> SourceRecord:
    comp = raw.get("component") or {}
    comp_name = comp.get("name") if isinstance(comp, dict) else (comp if isinstance(comp, str) else None)
    return SourceRecord(
        id=str(raw.get("id") or raw.get("source_id") or ""),
        name=raw.get("name") or raw.get("source_name") or "",
        component=comp_name,
        active=raw.get("active"),
        created_at=raw.get("created_at") or raw.get("createdAt"),
        raw=raw,
    )


@chat.function(
    "list_sources",
    "List event sources in the connected Pipedream workspace -- their component, active state, and webhook endpoint if any.",
    action_type="read", chain_callable=True,
    data_model=SourceList,
)
async def list_sources(ctx, params: ListSourcesParams) -> ActionResult:
    """List event sources in the connected workspace."""
    conn, err = await resolve_or_error(ctx, params.connection_id)
    if err:
        return err
    try:
        data = await pc.request(conn, "GET", "/sources", params={"limit": params.limit})
    except pc.PipedreamError as exc:
        return ActionResult.error(exc.code, exc.message)
    items = data if isinstance(data, list) else (data.get("data") or data.get("sources") or [])
    sources = [_src(s) for s in items if isinstance(s, dict)]
    return ActionResult.success(SourceList(sources=sources, count=len(sources)), summary="Sources listed.")


@chat.function(
    "get_source",
    "Read one Pipedream event source in full by id -- component, config, and its webhook/schedule endpoint.",
    action_type="read", chain_callable=True,
    data_model=SourceRecord,
)
async def get_source(ctx, params: SourceIdParams) -> ActionResult:
    """Read one event source in full by id."""
    conn, err = await resolve_or_error(ctx, params.connection_id)
    if err:
        return err
    try:
        data = await pc.request(conn, "GET", f"/sources/{params.source_id}")
    except pc.PipedreamError as exc:
        return ActionResult.error(exc.code, exc.message)
    src = data.get("data") if isinstance(data, dict) and isinstance(data.get("data"), dict) else data
    return ActionResult.success(_src(src), summary="Source retrieved.")


@chat.function(
    "create_source",
    "Create a new Pipedream event source from a component key (e.g. 'http-new-requests', 'timer-interval') with optional component config.",
    action_type="write", chain_callable=True,
    event="pipedream-connector.source.created",
    effects=["pipedream.source.created"],
    data_model=SourceRecord,
)
async def create_source(ctx, params: CreateSourceParams) -> ActionResult:
    """Create a new event source from a component key."""
    conn, err = await resolve_or_error(ctx, params.connection_id)
    if err:
        return err
    body: dict = {"key": params.component_key, "name": params.name}
    if params.configured_props_json:
        try:
            import json as _json
            body["configured_props"] = _json.loads(params.configured_props_json)
        except ValueError:
            return ActionResult.error(pc.PD_VALIDATION, "configured_props_json is not valid JSON.")
    try:
        data = await pc.request(conn, "POST", "/sources", json_body=body)
    except pc.PipedreamError as exc:
        return ActionResult.error(exc.code, exc.message)
    src = data.get("data") if isinstance(data, dict) and isinstance(data.get("data"), dict) else data
    return ActionResult.success(_src(src), summary="Source created.")


@chat.function(
    "update_source",
    "Update a Pipedream event source's name. Only given fields change.",
    action_type="write", chain_callable=True,
    event="pipedream-connector.source.updated",
    effects=["pipedream.source.updated"],
    data_model=SourceRecord,
)
async def update_source(ctx, params: UpdateSourceParams) -> ActionResult:
    """Update a source's name. Only given fields change."""
    conn, err = await resolve_or_error(ctx, params.connection_id)
    if err:
        return err
    if not params.name:
        return ActionResult.error(pc.PD_VALIDATION, "Nothing to update: pass at least name.")
    try:
        data = await pc.request(conn, "PUT", f"/sources/{params.source_id}", json_body={"name": params.name})
    except pc.PipedreamError as exc:
        return ActionResult.error(exc.code, exc.message)
    src = data.get("data") if isinstance(data, dict) and isinstance(data.get("data"), dict) else data
    return ActionResult.success(_src(src), summary="Source updated.")


@chat.function(
    "delete_source",
    "Permanently delete a Pipedream event source by id -- it stops emitting and its subscriptions die with it. Cannot be undone.",
    action_type="destructive", chain_callable=True,
    event="pipedream-connector.source.deleted",
    effects=["pipedream.source.deleted"],
    data_model=DeleteResult,
)
async def delete_source(ctx, params: SourceIdParams) -> ActionResult:
    """Permanently delete an event source by id."""
    conn, err = await resolve_or_error(ctx, params.connection_id)
    if err:
        return err
    try:
        await pc.request(conn, "DELETE", f"/sources/{params.source_id}")
    except pc.PipedreamError as exc:
        return ActionResult.error(exc.code, exc.message)
    return ActionResult.success(DeleteResult(deleted=True, id=params.source_id), summary="Source deleted.")


@chat.function(
    "list_source_events",
    "List events emitted by one Pipedream event source, most recent first, optionally since an ISO 8601 timestamp.",
    action_type="read", chain_callable=True,
    data_model=EventList,
)
async def list_source_events(ctx, params: ListSourceEventsParams) -> ActionResult:
    """List events emitted by a source, optionally since a timestamp."""
    conn, err = await resolve_or_error(ctx, params.connection_id)
    if err:
        return err
    q: dict = {"limit": params.limit}
    if params.since:
        q["since"] = params.since
    try:
        data = await pc.request(conn, "GET", f"/sources/{params.source_id}/events", params=q)
    except pc.PipedreamError as exc:
        return ActionResult.error(exc.code, exc.message)
    items = data if isinstance(data, list) else (data.get("data") or data.get("events") or [])
    events = [
        EventRecord(
            id=str(e.get("id") or e.get("event_id") or ""),
            emitted_at=e.get("emitted_at") or e.get("ts") or e.get("created_at"),
            raw=e,
        )
        for e in items if isinstance(e, dict)
    ]
    return ActionResult.success(EventList(events=events, count=len(events)), summary="Source events listed.")
