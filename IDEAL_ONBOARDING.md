# Pipedream Connector — Ideal Onboarding (first launch)

Per ONBOARDING_FIRST_LAUNCH_STANDARD.md. Written BEFORE panels.py.

## Who the user is
A developer/ops person who runs workflows or event sources on Pipedream (or embeds Pipedream Connect for their own end users) and wants to see and manage that estate from Imperal chat/panel.

## What they need in hand before connecting
- A Pipedream account with at least one workspace.
- An **OAuth client** created in Pipedream: Account Settings → OAuth Clients → create → `client_id` + `client_secret`.
- (Optional, for the Connect surface) their **project id** (`proj_...`) and which environment they use (`development`/`production`).

## First-launch sequence (target: under 2 minutes)
1. User opens the app → left sidebar shows the connect form (labels on every input, contextual placeholders — never bare inputs).
2. User pastes `client_id`, `client_secret`, optional label, optional `project_id`, picks environment.
3. `connect_pipedream` verifies the pair by actually exchanging it for an access token AND listing one page of workflows — if either fails, nothing is saved and the error says exactly which step failed.
4. On success the sidebar flips to the connected state: workspace label, environment badge, and the next three useful actions (list workflows, workspace overview, list sources).
5. The "How do I set this up?" overlay (ghost button, always available) explains where the OAuth client lives in Pipedream's UI — this text lives ONLY in the overlay, never duplicated as static sidebar text.
6. Settings (center slot) holds disconnect + environment change; secrets (right slot) holds the stored credential metadata (never values).

## Failure empathy
- Wrong client pair → "OAuth exchange failed: invalid_client" — told to re-check Account Settings → OAuth Clients, not to "contact support".
- Valid pair but zero workflows → success anyway, with a hint that creating workflows happens in Pipedream's own builder (out of connector scope).
- Connect-surface calls without a saved project_id → clear actionable error: save one via settings or pass it per-call.
