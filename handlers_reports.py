"""Value-add reports: workspace overview + stale-source / unhealthy-account scans."""
from __future__ import annotations

from imperal_sdk import ActionResult

import pipedream_client as pc
from app import chat
from handlers_connection import project_or_error, resolve_or_error
from schemas import ConnectionIdParams, GenericResult, OverviewReport


@chat.function(
    "get_workspace_overview",
    "Value-add report: one-glance Pipedream workspace health snapshot -- workflow/source/subscription counts, and (if a project id is saved) Connect connected-account counts with how many are unhealthy.",
    action_type="read", chain_callable=True,
    data_model=OverviewReport,
)
async def get_workspace_overview(ctx, params: ConnectionIdParams) -> ActionResult:
    """One-glance workspace health snapshot across workflows, sources, subscriptions and Connect accounts."""
    conn, err = await resolve_or_error(ctx, params.connection_id)
    if err:
        return err
    notes: list[str] = []
    workflows = []
    try:
        wf_data = await pc.request(conn, "GET", "/workflows", params={"limit": 200})
        workflows = wf_data if isinstance(wf_data, list) else (wf_data.get("data") or wf_data.get("workflows") or [])
    except pc.PipedreamError as exc:
        if exc.code == pc.PD_NOT_FOUND or "not found" in exc.message.lower():
            notes.append("Workflows endpoint not exposed for workspace OAuth credentials.")
        else:
            return ActionResult.error(exc.code, exc.message)

    sources = []
    try:
        src_data = await pc.request(conn, "GET", "/sources", params={"limit": 200})
        sources = src_data if isinstance(src_data, list) else (src_data.get("data") or src_data.get("sources") or [])
    except pc.PipedreamError as exc:
        if exc.code == pc.PD_NOT_FOUND or "not found" in exc.message.lower():
            notes.append("Sources endpoint not exposed directly; use org-scoped sources.")
        else:
            return ActionResult.error(exc.code, exc.message)

    subscriptions = []
    try:
        sub_data = await pc.request(conn, "GET", "/subscriptions", params={"limit": 200})
        subscriptions = sub_data if isinstance(sub_data, list) else (sub_data.get("data") or sub_data.get("subscriptions") or [])
    except pc.PipedreamError:
        subscriptions = []
        notes.append("Subscriptions endpoint not reachable with these credentials; count omitted.")

    acct_count = None
    unhealthy = None
    pid = conn.get("project_id") or ""
    if pid:
        try:
            acc_data = await pc.request(conn, "GET", f"/connect/{pid}/accounts", params={"limit": 200}, connect_surface=True)
            accounts = acc_data.get("data") if isinstance(acc_data, dict) else acc_data
            if isinstance(accounts, list):
                acct_count = len(accounts)
                unhealthy = sum(1 for a in accounts if isinstance(a, dict) and (a.get("dead") or a.get("healthy") is False))
        except pc.PipedreamError as exc:
            notes.append(f"Connect surface check failed: {exc.message}")
    else:
        notes.append("No project_id saved -- Connect surface not scanned.")

    if not workflows:
        notes.append("No workflows found -- create one with create_workflow or in the Pipedream UI.")
    if unhealthy:
        notes.append(f"{unhealthy} connected account(s) unhealthy -- re-auth needed by those end users.")

    return ActionResult.success(OverviewReport(
        connection_id=conn["id"],
        label=conn.get("label", ""),
        workflow_count=len(workflows),
        source_count=len(sources),
        subscription_count=len(subscriptions),
        connected_account_count=acct_count,
        unhealthy_accounts=unhealthy,
        notes=notes,
    ), summary="Workspace overview retrieved.")


@chat.function(
    "get_unhealthy_accounts_report",
    "Value-add report: scan Connect connected accounts in the project and flag every one whose credentials are dead or unhealthy, so those end users can be asked to re-connect.",
    action_type="read", chain_callable=True,
    data_model=GenericResult,
)
async def get_unhealthy_accounts_report(ctx, params: ConnectionIdParams) -> ActionResult:
    """Flag Connect connected accounts that are unhealthy or dead."""
    conn, err = await resolve_or_error(ctx, params.connection_id)
    if err:
        return err
    pid, perr = project_or_error(conn)
    if perr:
        return perr
    try:
        data = await pc.request(conn, "GET", f"/connect/{pid}/accounts", params={"limit": 200}, connect_surface=True)
    except pc.PipedreamError as exc:
        return ActionResult.error(exc.code, exc.message)
    accounts = data.get("data") if isinstance(data, dict) else data
    if not isinstance(accounts, list):
        accounts = []
    flagged = [
        {
            "id": a.get("id"),
            "external_user_id": a.get("external_id") or a.get("external_user_id"),
            "app": (a.get("app") or {}).get("name_slug") if isinstance(a.get("app"), dict) else a.get("app"),
            "dead": a.get("dead"),
            "healthy": a.get("healthy"),
        }
        for a in accounts
        if isinstance(a, dict) and (a.get("dead") or a.get("healthy") is False)
    ]
    return ActionResult.success(GenericResult(
        ok=True,
        detail={
            "scanned": len(accounts),
            "unhealthy_count": len(flagged),
            "unhealthy_accounts": flagged,
        },
    ), summary="Unhealthy accounts report retrieved.")
