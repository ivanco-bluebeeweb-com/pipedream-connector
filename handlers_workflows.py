"""Workflow and subscription tools (REST API v1): CRUD + subscription wiring."""
from __future__ import annotations

from imperal_sdk import ActionResult

import pipedream_client as pc
from app import chat
from handlers_connection import resolve_or_error
from schemas import (
    CreateSubscriptionParams, CreateWorkflowParams, DeleteResult,
    ListSubscriptionsParams, ListWorkflowsParams, SubscriptionIdParams,
    SubscriptionList, SubscriptionRecord, UpdateWorkflowParams,
    WorkflowIdParams, WorkflowList, WorkflowRecord,
)


def _wf(raw: dict) -> WorkflowRecord:
    steps = raw.get("steps")
    return WorkflowRecord(
        id=str(raw.get("id") or raw.get("workflow_id") or ""),
        name=raw.get("name") or raw.get("workflow_name") or "",
        active=raw.get("active"),
        created_at=raw.get("created_at") or raw.get("createdAt"),
        updated_at=raw.get("updated_at") or raw.get("updatedAt"),
        steps=len(steps) if isinstance(steps, list) else None,
        trigger=raw.get("trigger") if isinstance(raw.get("trigger"), dict) else None,
        raw=raw,
    )


@chat.function(
    "list_workflows",
    "List workflows in the connected Pipedream workspace, newest first.",
    action_type="read", chain_callable=True,
    data_model=WorkflowList,
)
async def list_workflows(ctx, params: ListWorkflowsParams) -> ActionResult:
    """List workflows in the connected Pipedream workspace, newest first."""
    conn, err = await resolve_or_error(ctx, params.connection_id)
    if err:
        return err
    try:
        data = await pc.request(conn, "GET", "/workflows", params={"limit": params.limit})
    except pc.PipedreamError as exc:
        return ActionResult.error(exc.code, exc.message)
    items = data if isinstance(data, list) else (data.get("data") or data.get("workflows") or [])
    workflows = [_wf(w) for w in items if isinstance(w, dict)]
    return ActionResult.success(WorkflowList(workflows=workflows, count=len(workflows)), summary="Workflows listed.")


@chat.function(
    "get_workflow",
    "Read one Pipedream workflow in full by id -- steps, trigger, and settings.",
    action_type="read", chain_callable=True,
    data_model=WorkflowRecord,
)
async def get_workflow(ctx, params: WorkflowIdParams) -> ActionResult:
    """Read one workflow in full by id."""
    conn, err = await resolve_or_error(ctx, params.connection_id)
    if err:
        return err
    try:
        data = await pc.request(conn, "GET", f"/workflows/{params.workflow_id}")
    except pc.PipedreamError as exc:
        return ActionResult.error(exc.code, exc.message)
    wf = data.get("data") if isinstance(data, dict) and isinstance(data.get("data"), dict) else data
    return ActionResult.success(_wf(wf), summary="Workflow retrieved.")


@chat.function(
    "create_workflow",
    "Create a new Pipedream workflow with a trigger (http/schedule/email/rss). Returns the new workflow id and, for http triggers, the generated endpoint URL.",
    action_type="write", chain_callable=True,
    event="pipedream-connector.workflow.created",
    effects=["pipedream.workflow.created"],
    data_model=WorkflowRecord,
)
async def create_workflow(ctx, params: CreateWorkflowParams) -> ActionResult:
    """Create a workflow with a trigger (http/schedule/email/rss)."""
    conn, err = await resolve_or_error(ctx, params.connection_id)
    if err:
        return err
    trigger: dict = {"type": params.trigger_type}
    if params.trigger_type == "schedule" and params.schedule:
        trigger["schedule"] = params.schedule
    body = {"name": params.name, "trigger": trigger}
    if params.org_id:
        body["org_id"] = params.org_id
    try:
        data = await pc.request(conn, "POST", "/workflows", json_body=body)
    except pc.PipedreamError as exc:
        return ActionResult.error(exc.code, exc.message)
    wf = data.get("data") if isinstance(data, dict) and isinstance(data.get("data"), dict) else data
    return ActionResult.success(_wf(wf), summary="Workflow created.")


@chat.function(
    "update_workflow",
    "Rename a Pipedream workflow or toggle its active state. Only given fields change.",
    action_type="write", chain_callable=True,
    event="pipedream-connector.workflow.updated",
    effects=["pipedream.workflow.updated"],
    data_model=WorkflowRecord,
)
async def update_workflow(ctx, params: UpdateWorkflowParams) -> ActionResult:
    """Update selected fields of an existing workflow. Only given fields change."""
    conn, err = await resolve_or_error(ctx, params.connection_id)
    if err:
        return err
    body: dict = {}
    if params.name:
        body["name"] = params.name
    if params.active is not None:
        body["active"] = params.active
    if not body:
        return ActionResult.error(pc.PD_VALIDATION, "Nothing to update: pass name and/or active.")
    try:
        data = await pc.request(conn, "PUT", f"/workflows/{params.workflow_id}", json_body=body)
    except pc.PipedreamError as exc:
        return ActionResult.error(exc.code, exc.message)
    wf = data.get("data") if isinstance(data, dict) and isinstance(data.get("data"), dict) else data
    return ActionResult.success(_wf(wf), summary="Workflow updated.")


@chat.function(
    "delete_workflow",
    "Permanently delete a Pipedream workflow by id. Cannot be undone -- its run history in Pipedream is kept by Pipedream but the workflow stops and is removed.",
    action_type="destructive", chain_callable=True,
    event="pipedream-connector.workflow.deleted",
    effects=["pipedream.workflow.deleted"],
    data_model=DeleteResult,
)
async def delete_workflow(ctx, params: WorkflowIdParams) -> ActionResult:
    """Permanently delete a workflow by id. Cannot be undone."""
    conn, err = await resolve_or_error(ctx, params.connection_id)
    if err:
        return err
    try:
        await pc.request(conn, "DELETE", f"/workflows/{params.workflow_id}")
    except pc.PipedreamError as exc:
        return ActionResult.error(exc.code, exc.message)
    return ActionResult.success(DeleteResult(deleted=True, id=params.workflow_id), summary="Workflow deleted.")


# ------------------------------------------------------------ subscriptions --

def _sub(raw: dict) -> SubscriptionRecord:
    return SubscriptionRecord(
        id=str(raw.get("id") or ""),
        emitter_id=str(raw.get("emitter_id") or raw.get("emitter") or ""),
        listener_id=str(raw.get("listener_id") or raw.get("listener") or ""),
        raw=raw,
    )


@chat.function(
    "list_subscriptions",
    "List subscriptions (source->listener event wiring) in the connected Pipedream workspace, optionally filtered to one emitter (source/workflow) or listener.",
    action_type="read", chain_callable=True,
    data_model=SubscriptionList,
)
async def list_subscriptions(ctx, params: ListSubscriptionsParams) -> ActionResult:
    """List event subscriptions wiring sources to listeners."""
    conn, err = await resolve_or_error(ctx, params.connection_id)
    if err:
        return err
    q: dict = {"limit": params.limit}
    if params.emitter_id:
        q["emitter_id"] = params.emitter_id
    if params.listener_id:
        q["listener_id"] = params.listener_id
    try:
        data = await pc.request(conn, "GET", "/subscriptions", params=q)
    except pc.PipedreamError as exc:
        return ActionResult.error(exc.code, exc.message)
    items = data if isinstance(data, list) else (data.get("data") or data.get("subscriptions") or [])
    subs = [_sub(s) for s in items if isinstance(s, dict)]
    return ActionResult.success(SubscriptionList(subscriptions=subs, count=len(subs)), summary="Subscriptions listed.")


@chat.function(
    "create_subscription",
    "Wire an event source's events to a listener (a workflow id or an HTTPS webhook URL). The emitter starts pushing events to the listener immediately.",
    action_type="write", chain_callable=True,
    event="pipedream-connector.subscription.created",
    effects=["pipedream.subscription.created"],
    data_model=SubscriptionRecord,
)
async def create_subscription(ctx, params: CreateSubscriptionParams) -> ActionResult:
    """Subscribe a listener (workflow or webhook URL) to a source's events."""
    conn, err = await resolve_or_error(ctx, params.connection_id)
    if err:
        return err
    body: dict = {"emitter_id": params.emitter_id}
    if params.listener_id:
        body["listener_id"] = params.listener_id
    elif params.listener_url:
        body["listener_url"] = params.listener_url
    else:
        return ActionResult.error(pc.PD_VALIDATION, "Pass listener_id (workflow) or listener_url (HTTPS webhook).")
    try:
        data = await pc.request(conn, "POST", "/subscriptions", json_body=body)
    except pc.PipedreamError as exc:
        return ActionResult.error(exc.code, exc.message)
    sub = data.get("data") if isinstance(data, dict) and isinstance(data.get("data"), dict) else data
    return ActionResult.success(_sub(sub), summary="Subscription created.")


@chat.function(
    "delete_subscription",
    "Permanently delete a subscription by id -- the emitter stops pushing events to that listener. The source and listener themselves are not touched.",
    action_type="destructive", chain_callable=True,
    event="pipedream-connector.subscription.deleted",
    effects=["pipedream.subscription.deleted"],
    data_model=DeleteResult,
)
async def delete_subscription(ctx, params: SubscriptionIdParams) -> ActionResult:
    """Permanently delete a subscription by id."""
    conn, err = await resolve_or_error(ctx, params.connection_id)
    if err:
        return err
    try:
        await pc.request(conn, "DELETE", f"/subscriptions/{params.subscription_id}")
    except pc.PipedreamError as exc:
        return ActionResult.error(exc.code, exc.message)
    return ActionResult.success(DeleteResult(deleted=True, id=params.subscription_id), summary="Subscription deleted.")
