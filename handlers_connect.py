"""Pipedream Connect surface tools: connected accounts, connect tokens,
deployed triggers, trigger webhooks (project-scoped, x-pd-environment)."""
from __future__ import annotations

from imperal_sdk import ActionResult

import pipedream_client as pc
from app import chat
from handlers_connection import project_or_error, resolve_or_error
from schemas import (
    ConnectedAccountIdParams, ConnectedAccountList, ConnectedAccountRecord,
    CreateConnectTokenParams, GenericResult, ListConnectedAccountsParams,
)


def _acct(raw: dict) -> ConnectedAccountRecord:
    app = raw.get("app") or {}
    return ConnectedAccountRecord(
        id=str(raw.get("id") or ""),
        app=app.get("name_slug") or app.get("name") or "" if isinstance(app, dict) else str(app or ""),
        external_user_id=raw.get("external_id") or raw.get("external_user_id") or "",
        healthy=raw.get("healthy"),
        dead=raw.get("dead"),
        created_at=raw.get("created_at"),
        raw=raw,
    )


@chat.function(
    "list_connected_accounts",
    "List Pipedream Connect connected accounts in a project -- your end users' linked app accounts (GitHub, Slack, ...), with health status. Filterable by external user or app slug.",
    action_type="read", chain_callable=True,
    data_model=ConnectedAccountList,
)
async def list_connected_accounts(ctx, params: ListConnectedAccountsParams) -> ActionResult:
    """List Connect connected accounts in a project, with health status."""
    conn, err = await resolve_or_error(ctx, params.connection_id)
    if err:
        return err
    pid, perr = project_or_error(conn, params.project_id)
    if perr:
        return perr
    q: dict = {"limit": params.limit}
    if params.external_user_id:
        q["external_user_id"] = params.external_user_id
    if params.app:
        q["app"] = params.app
    try:
        data = await pc.request(conn, "GET", f"/connect/{pid}/accounts", params=q, connect_surface=True)
    except pc.PipedreamError as exc:
        return ActionResult.error(exc.code, exc.message)
    items = data.get("data") if isinstance(data, dict) else data
    if not isinstance(items, list):
        items = []
    accounts = [_acct(a) for a in items if isinstance(a, dict)]
    return ActionResult.success(ConnectedAccountList(accounts=accounts, count=len(accounts)), summary="Connected accounts listed.")


@chat.function(
    "get_connected_account",
    "Read one Pipedream Connect connected account in full by id -- which app, which external user, credential health (never the credentials themselves).",
    action_type="read", chain_callable=True,
    data_model=ConnectedAccountRecord,
)
async def get_connected_account(ctx, params: ConnectedAccountIdParams) -> ActionResult:
    """Read one connected account in full by id."""
    conn, err = await resolve_or_error(ctx, params.connection_id)
    if err:
        return err
    pid, perr = project_or_error(conn, params.project_id)
    if perr:
        return perr
    try:
        data = await pc.request(conn, "GET", f"/connect/{pid}/accounts/{params.account_id}", connect_surface=True)
    except pc.PipedreamError as exc:
        return ActionResult.error(exc.code, exc.message)
    acct = data.get("data") if isinstance(data, dict) and isinstance(data.get("data"), dict) else data
    return ActionResult.success(_acct(acct), summary="Connected account retrieved.")


@chat.function(
    "delete_connected_account",
    "Permanently delete a Pipedream Connect connected account -- revokes that end-user link; anything using it stops working. Cannot be undone.",
    action_type="destructive", chain_callable=True,
    event="pipedream-connector.connected_account.deleted",
    effects=["pipedream.connected_account.deleted"],
    data_model=GenericResult,
)
async def delete_connected_account(ctx, params: ConnectedAccountIdParams) -> ActionResult:
    """Permanently remove a connected account from the project."""
    conn, err = await resolve_or_error(ctx, params.connection_id)
    if err:
        return err
    pid, perr = project_or_error(conn, params.project_id)
    if perr:
        return perr
    try:
        await pc.request(conn, "DELETE", f"/connect/{pid}/accounts/{params.account_id}", connect_surface=True)
    except pc.PipedreamError as exc:
        return ActionResult.error(exc.code, exc.message)
    return ActionResult.success(GenericResult(ok=True, id=params.account_id, detail={"deleted": True}), summary="Connected account deleted.")


@chat.function(
    "create_connect_token",
    "Mint a short-lived, single-use Pipedream Connect token scoped to one of your end users (external_user_id) -- hand it to your frontend so that user can run the account-connection flow.",
    action_type="write", chain_callable=True,
    event="pipedream-connector.connect_token.created",
    effects=["pipedream.connect_token.created"],
    data_model=GenericResult,
)
async def create_connect_token(ctx, params: CreateConnectTokenParams) -> ActionResult:
    """Mint a short-lived Connect token scoped to an external user id."""
    conn, err = await resolve_or_error(ctx, params.connection_id)
    if err:
        return err
    pid, perr = project_or_error(conn, params.project_id)
    if perr:
        return perr
    body: dict = {"external_user_id": params.external_user_id}
    if params.webhook_uri:
        body["webhook_uri"] = params.webhook_uri
    try:
        data = await pc.request(conn, "POST", f"/connect/{pid}/tokens", json_body=body, connect_surface=True)
    except pc.PipedreamError as exc:
        return ActionResult.error(exc.code, exc.message)
    payload = data if isinstance(data, dict) else {}
    return ActionResult.success(GenericResult(
        ok=True,
        id=str(payload.get("token") or ""),
        detail={
            "connect_link_url": payload.get("connect_link_url"),
            "expires_at": payload.get("expires_at"),
            "external_user_id": params.external_user_id,
        },
    ), summary="Connect token created.")
