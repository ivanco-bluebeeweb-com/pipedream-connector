# Pipedream Connector — Preparation

Per the App Preparation Standard (4 phases) + NEW_APP_TASK_STANDARD. Task: #2143 in BBW Imperal Apps.

## Phase 1 — Discovery
See CONNECTOR_DISCOVERY.md (two REST surfaces: v1 workflow/source management + project-scoped Connect API; OAuth client-credentials primary auth).

## Phase 2 — Architecture decisions

### File layout (split-handler pattern, proven across Bitwarden/Expensify/Zscaler)
- `app.py` — Extension instance, `ext.secret("pipedream_connections")`, `@ext.health_check`, ChatExtension registration.
- `main.py` — thin entry (imports ext for the loader).
- `pipedream_client.py` — HTTP client: OAuth token exchange + cache (expires_in honoured, refresh on 401 once, 429/5xx retryable with bounded backoff+jitter), typed error payloads (`code`, `message`).
- `schemas.py` — Pydantic params + result models for every tool (V17/V18/V23 compliant: typed params, `-> ActionResult`, data_model on reads).
- `handlers_connection.py` — connect (verify-then-save), list_connections, disconnect, resolve_connection helpers.
- `handlers_workflows.py` — workflow CRUD + subscription CRUD.
- `handlers_sources.py` — source CRUD + source events.
- `handlers_connect.py` — project-scoped Connect surface: connected accounts, connect tokens, deployed triggers, trigger webhooks.
- `handlers_reports.py` — workspace overview, stale-source report, event-error scan.
- `panels.py` — left connect panel + overlay help (no duplicated instructions), per UI_INTERFACE_STANDARD.
- `panels_settings.py` — center settings slot + right secrets slot.
- `icon.svg` — unique SVG (NOT the shared 677-byte one — see Bitwarden lesson).
- `imperal.json` — generated via `imperal build` (never hand-edited).
- `tool-prices.json` — per-action prices, saved to platform BEFORE submit (standing rule).

### Conventions
- Every write/destructive fn: `event="pipedream-connector.<n>"`, `effects=[...]`, `chain_callable=True`, docstring.
- Destructive fns (`delete_*`) use `action_type="destructive"` per the 1Password/released-app pattern.
- Every error return: `ActionResult.error(msg, code=...)` with app-declared codes (`PD_*`) — V32.
- LLM names all < 64 chars (`pipedream-connector__<fn>` max = 20+2+~30 — fine).
- No `full_width` on Stack/Form; `ui.Input(param_name=...)`; labels via `ui.Text(variant="label")` with contextual placeholders (task #2809 lesson).
- 429 → retryable (task #2359); token cached between calls (task #2356).

## Phase 3 — Build order
1. client + schemas → 2. handlers (connection → workflows → sources → connect → reports) → 3. panels → 4. `imperal validate` → 5. `imperal build` → 6. git init/commit/push → 7. deploy → 8. save_pricing (verify) → 9. submit_for_review.

## Phase 4 — Gates
- Local validate: 0 errors, 0 warnings (V12 INFO acceptable, matches released apps).
- Deploy: expect 21/21; if 20/21 with no detail, log under #2845 pattern.
- Pricing: verify stored values match tool-prices.json exactly (task #2848 — retry once on mismatch, then report).
