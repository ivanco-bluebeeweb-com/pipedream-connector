"""Panel UI -- connect form + connection list, per ~/UI_INTERFACE_STANDARD.md:
every Input has its own visible label + contextual placeholder, the form
stretches full sidebar width with its content stretched inside, and the
"How do I set this up?" text lives ONLY in the help modal (never duplicated
as static sidebar text). The "App settings" button is always LAST."""
from __future__ import annotations

from imperal_sdk import ui

from app import ext
import handlers_connection as h


def _settings_button() -> ui.UINode:
    return ui.Button(
        "App settings", variant="secondary", size="sm", full_width=True,
        icon="settings", on_click=ui.Call("__panel__pipedream_settings"),
    )


def _help_modal() -> ui.UINode:
    return ui.Modal(
        trigger=ui.Button("How do I set this up?", variant="ghost", size="sm", full_width=True),
        title="Connecting Pipedream",
        children=[
            ui.Text(
                "1. In Pipedream, open Account Settings > OAuth Clients and create a client -- "
                "copy its client_id and client_secret.",
                variant="body",
            ),
            ui.Text(
                "2. Paste both here and connect. We verify the pair by exchanging it for a token "
                "and listing one workflow before anything is saved.",
                variant="body",
            ),
            ui.Text(
                "3. Optional: to manage the Connect surface (your end users' connected accounts), "
                "also paste your project id (starts with proj_) and pick development or production.",
                variant="body",
            ),
        ],
    )


def _connect_form() -> ui.UINode:
    return ui.Form(
        action="__tool__connect_pipedream",
        align="stretch",
        children=[
            ui.Text("Label", variant="label"),
            ui.Input(param_name="label", placeholder="e.g. Acme Corp workspace"),
            ui.Text("Client ID", variant="label"),
            ui.Input(param_name="client_id", placeholder="OAuth client id from Pipedream settings"),
            ui.Text("Client secret", variant="label"),
            ui.Input(param_name="client_secret", placeholder="OAuth client secret"),
            ui.Text("Project ID (optional)", variant="label"),
            ui.Input(param_name="project_id", placeholder="proj_... -- only for the Connect surface"),
            ui.Text("Environment", variant="label"),
            ui.Input(param_name="environment", placeholder="development or production"),
            ui.Button("Connect Pipedream", variant="primary", full_width=True, submit=True),
        ],
    )


def _connection_row(c: dict) -> ui.UINode:
    label = c.get("label") or "Pipedream workspace"
    env = c.get("environment", "development")
    pid = c.get("project_id") or ""
    meta = f"{env}" + (f" · {pid}" if pid else "")
    return ui.Stack(direction="v", gap=1, children=[
        ui.Text(label, variant="body"),
        ui.Text(meta, variant="caption"),
    ])


def _connected_block(conns: list[dict]) -> ui.UINode:
    children: list[ui.UINode] = []
    for i, c in enumerate(conns):
        if i > 0:
            children.append(ui.Divider())
        children.append(_connection_row(c))
    children.append(ui.Divider())
    children.append(ui.Button("List workflows", variant="ghost", size="sm", full_width=True,
                              on_click=ui.Call("__tool__list_workflows")))
    children.append(ui.Button("Workspace overview", variant="ghost", size="sm", full_width=True,
                              on_click=ui.Call("__tool__get_workspace_overview")))
    children.append(ui.Button("List sources", variant="ghost", size="sm", full_width=True,
                              on_click=ui.Call("__tool__list_sources")))
    children.append(ui.Button("List connected accounts", variant="ghost", size="sm", full_width=True,
                              on_click=ui.Call("__tool__list_connected_accounts")))
    return ui.Stack(direction="v", gap=2, children=children)


@ext.panel("pipedream_connect", title="Pipedream", slot="left")
async def pipedream_connect(ctx) -> ui.UINode:
    conns = await h._load_connections(ctx)
    blocks: list[ui.UINode] = []
    if conns:
        blocks.append(_connected_block(conns))
        blocks.append(ui.Divider())
        blocks.append(ui.Text("Add another workspace", variant="heading"))
    blocks.append(_connect_form())
    blocks.append(_help_modal())
    blocks.append(_settings_button())
    return ui.Stack(direction="v", gap=3, children=blocks)
