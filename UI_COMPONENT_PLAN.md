# Pipedream Connector — UI Component Plan

Per ONBOARDING_FIRST_LAUNCH_STANDARD.md + UI_INTERFACE_STANDARD.md (labels on every input, contextual placeholders, form container stretched full-width of the left sidebar, no sidebar text duplicating the overlay). Written BEFORE panels.py.

## Slots

### 1. Left sidebar — `pipedream_connect` (title "Pipedream")
Flat list, no decorated cards (task #2107 rule).
- **Not connected state:**
  - `ui.Form` (stretched full sidebar width; inner content stretched):
    - `ui.Text("Label", variant="label")` + `ui.Input(param_name="label", placeholder="e.g. Acme Corp workspace")`
    - `ui.Text("Client ID", variant="label")` + `ui.Input(param_name="client_id", placeholder="OAuth client id from Pipedream settings")`
    - `ui.Text("Client secret", variant="label")` + `ui.Input(param_name="client_secret", placeholder="OAuth client secret")`
    - `ui.Text("Project ID (optional, for Connect)", variant="label")` + `ui.Input(param_name="project_id", placeholder="proj_... — only for Connect surface")`
    - `ui.Text("Environment", variant="label")` + `ui.Input(param_name="environment", placeholder="development or production")`
    - submit: "Connect Pipedream"
  - `ui.Modal` trigger: ghost button "How do I set this up?" (full_width=True)
  - `ui.Button("App settings", variant="secondary", size="sm", full_width=True)` — ALWAYS the LAST element.
- **Connected state (per connection):**
  - Connection row: label + environment badge + status.
  - Action rows: "List workflows", "Workspace overview", "List sources", "List connected accounts" (link-style buttons opening center slot).
  - Ghost "How do I set this up?" + settings button last.

### 2. Overlay — `pipedream_connect_help` (title "How do I set this up?")
Step-by-step: open Pipedream → Account Settings → OAuth Clients → create client → copy id/secret; where to find project id (`proj_...`); what development vs production environment means. This text exists ONLY here.

### 3. Center slot — `pipedream_settings`
Connection list with per-connection: environment change (development ⇄ production), project_id update, disconnect (destructive, confirm copy). Per-connection detail view follows the Back Navigation Affordance (task #1912).

### 4. Right slot — `pipedream_secrets`
`ext.secret("pipedream_connections")` metadata only: which connections exist, masked client_id prefix, created/updated timestamps. Values never rendered.

## Explicit non-goals
- No `full_width` on `ui.Stack`/`ui.Form` (task #2809 — invalid kwargs, caught only on redeploy).
- No `name=` on `ui.Input` — always `param_name=`.
- No static instructions text in the sidebar that duplicates the overlay.
- Settings button is always last in the sidebar (UI_INTERFACE_STANDARD).
