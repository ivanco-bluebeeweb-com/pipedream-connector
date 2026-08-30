"""App settings panel (center slot): connection management -- disconnect lives
here ONLY (never in the sidebar), plus a read-only view of saved connection
metadata (never secret values)."""
from __future__ import annotations

from imperal_sdk import ui

from app import ext
import handlers_connection as h


@ext.panel("pipedream_settings", title="Pipedream settings", slot="center")
async def pipedream_settings(ctx) -> ui.UINode:
    conns = await h._load_connections(ctx)
    if not conns:
        return ui.Stack(direction="v", gap=3, children=[
            ui.Text("No Pipedream connections saved yet.", variant="body"),
            ui.Text("Use the left panel to connect a workspace first.", variant="caption"),
        ])

    children: list[ui.UINode] = [
        ui.Text("Saved connections", variant="heading"),
        ui.Text("Secret values are never shown here.", variant="caption"),
    ]
    for c in conns:
        label = c.get("label") or "Pipedream workspace"
        env = c.get("environment") or "development"
        pid = c.get("project_id") or "—"
        children.append(ui.Divider())
        children.append(ui.Stack(direction="v", gap=1, children=[
            ui.Text(label, variant="body"),
            ui.Text(f"client {h._mask(c.get('client_id',''))} · env {env} · project {pid}", variant="caption"),
        ]))
        children.append(ui.Form(
            action="__tool__disconnect_pipedream",
            align="stretch",
            children=[
                ui.Input(param_name="connection_id", value=c.get("id", ""), hidden=True),
                ui.Button("Disconnect this workspace", variant="danger", size="sm", full_width=True),
            ],
        ))
    return ui.Stack(direction="v", gap=3, children=children)


@ext.panel("pipedream_secrets", title="Pipedream secrets", slot="right")
async def pipedream_secrets(ctx) -> ui.UINode:
    conns = await h._load_connections(ctx)
    if not conns:
        return ui.Text("No saved Pipedream credentials.", variant="caption")
    rows = [
        ui.Text(f"• {c.get('label') or 'workspace'} — client {h._mask(c.get('client_id',''))}", variant="caption")
        for c in conns
    ]
    return ui.Stack(direction="v", gap=2, children=[
        ui.Text("Stored credential metadata (values are encrypted, never displayed):", variant="caption"),
        *rows,
    ])
