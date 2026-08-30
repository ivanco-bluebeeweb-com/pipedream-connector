"""Extension declaration, secrets, lifecycle hooks.

WHY BYOK: the user's own Pipedream workspace (workflows, event sources,
subscriptions) and optionally their Pipedream Connect project (connected
accounts, deployed triggers for their own end users) are managed via their
own OAuth client credentials -- nothing is hosted or proxied by Imperal
beyond the request itself.

WHY OAUTH2 CLIENT_CREDENTIALS, CONFIRMED against pipedream.com/docs/rest-api/auth
and pipedream.com/docs/connect/api-reference/authentication, 2026-08-30:
the Pipedream REST API v1 and the Connect API both accept short-lived
OAuth access tokens minted from a workspace OAuth client (Account Settings
> OAuth Clients) via POST /v1/oauth/token (grant_type=client_credentials).
The Connect surface additionally accepts single-use Connect tokens, but the
server-side OAuth access token is the primary credential for management --
so one saved client_id/client_secret pair serves BOTH surfaces.
"""
from __future__ import annotations

from imperal_sdk import ChatExtension, Extension

ext = Extension(
    "pipedream-connector",
    version="0.1.0",
    display_name="Pipedream",
    icon="icon.svg",
    capabilities=["pipedream:read", "pipedream:write"],
    description=(
        "Connect your own Pipedream workspace (REST API v1, OAuth client_credentials) to manage "
        "workflows, event sources, subscriptions, and source events -- plus the project-scoped "
        "Connect surface (connected accounts, connect tokens, deployed triggers, trigger webhooks) "
        "and workspace health reports."
    ),
)

chat = ChatExtension(ext, tool_name="pipedream")

ext.secret(
    "pipedream_connections", "JSON array of saved Pipedream connections (client_id/client_secret, label, project_id, environment).",
    required=False, write_mode="extension", max_bytes=65536, rotation_hint_days=365,
)


@ext.health_check
async def health_check(ctx):
    """Report whether any saved Pipedream connections exist (cheap, no network)."""
    raw = await ctx.secrets.get("pipedream_connections")
    return {"ok": True, "has_connections": bool(raw)}
