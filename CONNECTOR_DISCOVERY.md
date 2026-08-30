# Pipedream Connector — Discovery

Date: 2026-08-30. Prepared per the Connector Discovery Standard (mandatory before Phase 3).

## Provider & product surfaces

Pipedream exposes **two distinct REST surfaces**; this connector covers both, explicitly:

### Surface A — Pipedream REST API v1 (workflow/source management)
- Base: `https://api.pipedream.com/v1`
- Auth: **two methods** (docs/rest-api/auth):
  1. **OAuth 2.0 client credentials** (recommended, server-side) — OAuth clients are created per-workspace in Pipedream account settings; token endpoint `POST /v1/oauth/token` (`grant_type=client_credentials`), short-lived `access_token` (3600s) sent as `Authorization: Bearer`.
  2. **User API key** — some endpoints (notably workflow create) historically require a user API key, not workspace OAuth.
- Resources (docs/rest-api/overview + api-reference):
  - **Workflows**: create, get, update, delete; inspect trigger/steps.
  - **Sources (event sources)**: create/get/update/delete; list sources in a workspace; source emits events on a schedule or webhook.
  - **Subscriptions**: connect a source's events to a listener (workflow or webhook URL).
  - **Webhooks**: source-level webhook endpoints.
  - **Workspaces/Orgs**: workspace info, list sources per workspace.
  - **Events**: fetch events emitted by a source (with pagination/since).

### Surface B — Pipedream Connect API (embedded managed-auth, project-scoped)
- Base: `https://api.pipedream.com/v1/connect/{project_id}` (project ids start `proj_`)
- Auth: OAuth access tokens (server-side client credentials, same OAuth client) **or** short-lived single-use **Connect tokens** (client-side, scoped to an `external_user_id`).
- Environment header: `x-pd-environment` = `development` | `production` (dev free on any plan; prod requires production access).
- Resources:
  - **Connect tokens** (`POST /tokens`) — mint short-lived tokens so an end user can run the account-connection flow.
  - **Connected accounts** — list/get/delete end-user account connections (OAuth or key-based) by external user id.
  - **Deployed triggers** — deploy/list/get/update/delete triggers on behalf of end users; **update trigger webhooks** (`PUT /deployed-triggers/{id}/webhooks`).
  - **Components/actions** — run prebuilt actions, configure props.
  - **Workflow invocation for end users** — HTTP trigger + headers `x-pd-environment`, `x-pd-external-user-id`.

## Auth decision for this connector (per Auth & Credential Lifecycle standard)
- **Primary: OAuth client credentials** (client_id + client_secret, workspace-scoped) — covers the widest surface and is the documented recommendation.
- Access tokens are cached between calls with `expires_in` honouring (fixes known gap #2356 — token caching pattern as applied in Zscaler).
- 401 → one forced token refresh + retry; 429 → retryable with backoff (fixes #2359); other 5xx → retry with jitter, bounded.
- Secrets go only through `ext.secret`; never logged, never echoed.

## Release scope (user-approved: "maximum functionality")
Full read/write across both surfaces:

- Connection lifecycle: connect (verify-then-save), list_connections, disconnect, health_check.
- Workflows: list, get, create, update, delete.
- Sources: list, get, create, update, delete; list source events.
- Subscriptions: list, create, delete.
- Connect (project-scoped): list connected accounts, get account, delete account; create connect token; list/get deployed triggers; update trigger webhooks; delete deployed trigger.
- Value-add reports: workspace overview (workflow/source/subscription counts, failing sources), stale-source report (sources with no recent events), event-error scan.

## Out of scope (v1)
- Building/editing workflow step code bodies beyond API-supported fields.
- Pipedream's own internal billing/plan management (no public API).
- SQL/data-store service (separate product surface).

## Rate limits & errors
- Bearer auth, JSON everywhere. Rate limiting returns 429 (handled as retryable).
- Project/environment isolation: Connect credentials in `development` never touch `production`.

## Evidence
- pipedream.com/docs/rest-api/overview, /rest-api/auth, /rest-api/api-reference/{workflows,sources}
- pipedream.com/docs/connect/api-reference/{introduction,authentication,create-connect-token,update-trigger-webhooks}
- pipedream.com/docs/connect/{managed-auth/tokens, managed-auth/environments, components/triggers, workflows, webhooks}
