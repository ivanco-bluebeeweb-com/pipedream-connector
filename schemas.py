"""Pydantic schemas for every Pipedream Connector tool (V17/V18/V23)."""
from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, Field


# ---------------------------------------------------------------- params ----

class ConnectPipedreamParams(BaseModel):
    label: str = Field(default="", description="A friendly name for this workspace, e.g. 'Acme Corp'.")
    client_id: str = Field(description="OAuth client_id from Pipedream Account Settings > OAuth Clients.")
    client_secret: str = Field(description="OAuth client_secret from the same OAuth Clients screen.")
    project_id: str = Field(default="", description="Optional Pipedream project id (proj_...) for the Connect surface.")
    environment: str = Field(default="development", description="Connect environment: 'development' or 'production'.")


class ConnectionIdParams(BaseModel):
    connection_id: str = Field(default="", description="Saved connection id; empty uses the most recent connection.")


class ListWorkflowsParams(BaseModel):
    connection_id: str = Field(default="", description="Saved connection id; empty uses the most recent connection.")
    limit: int = Field(default=50, ge=1, le=200, description="Max workflows to return (1-200).")


class WorkflowIdParams(BaseModel):
    connection_id: str = Field(default="", description="Saved connection id; empty uses the most recent connection.")
    workflow_id: str = Field(description="Workflow id, e.g. 'p_abc123'.")


class CreateWorkflowParams(BaseModel):
    connection_id: str = Field(default="", description="Saved connection id; empty uses the most recent connection.")
    name: str = Field(description="Workflow name shown in the Pipedream UI.")
    trigger_type: str = Field(default="http", description="Trigger kind: 'http', 'schedule', 'email', or 'rss'.")
    schedule: str = Field(default="", description="Cron expression, required when trigger_type='schedule' (e.g. '0 9 * * *').")


class UpdateWorkflowParams(BaseModel):
    connection_id: str = Field(default="", description="Saved connection id; empty uses the most recent connection.")
    workflow_id: str = Field(description="Workflow id, e.g. 'p_abc123'.")
    name: str = Field(default="", description="New workflow name; only given fields change.")


class ListSubscriptionsParams(BaseModel):
    connection_id: str = Field(default="", description="Saved connection id; empty uses the most recent connection.")
    emitter_id: str = Field(default="", description="Optional: only subscriptions where this source/workflow emits events.")
    listener_id: str = Field(default="", description="Optional: only subscriptions delivered to this listener id.")


class CreateSubscriptionParams(BaseModel):
    connection_id: str = Field(default="", description="Saved connection id; empty uses the most recent connection.")
    emitter_id: str = Field(description="Source (or workflow) id whose events feed this subscription.")
    listener_id: str = Field(default="", description="Workflow id to receive events; leave empty when using webhook_url.")
    webhook_url: str = Field(default="", description="HTTPS URL to receive events instead of a workflow; leave empty when using listener_id.")


class SubscriptionIdParams(BaseModel):
    connection_id: str = Field(default="", description="Saved connection id; empty uses the most recent connection.")
    subscription_id: str = Field(description="Subscription id.")


class ListSourcesParams(BaseModel):
    connection_id: str = Field(default="", description="Saved connection id; empty uses the most recent connection.")
    limit: int = Field(default=50, ge=1, le=200, description="Max sources to return (1-200).")


class SourceIdParams(BaseModel):
    connection_id: str = Field(default="", description="Saved connection id; empty uses the most recent connection.")
    source_id: str = Field(description="Source id, e.g. 'dc_abc123'.")


class CreateSourceParams(BaseModel):
    connection_id: str = Field(default="", description="Saved connection id; empty uses the most recent connection.")
    name: str = Field(description="Source name shown in the Pipedream UI.")
    component_id: str = Field(description="Component id of the source, e.g. 'http-new-requests' or an app component id.")
    configured_props_json: str = Field(default="{}", description="JSON object of configured props for the component (as a string).")


class UpdateSourceParams(BaseModel):
    connection_id: str = Field(default="", description="Saved connection id; empty uses the most recent connection.")
    source_id: str = Field(description="Source id, e.g. 'dc_abc123'.")
    name: str = Field(default="", description="New source name; only given fields change.")


class ListSourceEventsParams(BaseModel):
    connection_id: str = Field(default="", description="Saved connection id; empty uses the most recent connection.")
    source_id: str = Field(description="Source id, e.g. 'dc_abc123'.")
    limit: int = Field(default=25, ge=1, le=100, description="Max events to return (1-100).")
    since: str = Field(default="", description="Optional ISO 8601 start, e.g. '2026-08-01T00:00:00Z'.")


class ListConnectedAccountsParams(BaseModel):
    connection_id: str = Field(default="", description="Saved connection id; empty uses the most recent connection.")
    project_id: str = Field(default="", description="Override the saved project id (proj_...).")
    external_user_id: str = Field(default="", description="Optional: only accounts of this external user id.")
    app: str = Field(default="", description="Optional: filter by app slug, e.g. 'github'.")
    limit: int = Field(default=50, ge=1, le=200, description="Max accounts to return (1-200).")


class ConnectedAccountIdParams(BaseModel):
    connection_id: str = Field(default="", description="Saved connection id; empty uses the most recent connection.")
    account_id: str = Field(description="Connected account id, e.g. 'apn_abc123'.")
    project_id: str = Field(default="", description="Override the saved project id (proj_...).")


class CreateConnectTokenParams(BaseModel):
    connection_id: str = Field(default="", description="Saved connection id; empty uses the most recent connection.")
    external_user_id: str = Field(description="Your end-user id the Connect token is scoped to.")
    project_id: str = Field(default="", description="Override the saved project id (proj_...).")
    webhook_uri: str = Field(default="", description="Optional HTTPS webhook for connection-lifecycle events.")


# --------------------------------------------------------------- results ----

class ConnectionRecord(BaseModel):
    id: str
    label: str
    client_id_masked: str
    project_id: str = ""
    environment: str = "development"


class ConnectionList(BaseModel):
    connections: list[ConnectionRecord]
    count: int


class WorkflowRecord(BaseModel):
    id: str = ""
    name: str = ""
    active: Optional[bool] = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None
    steps: Optional[int] = None
    trigger: Optional[dict] = None
    raw: Optional[dict] = None


class WorkflowList(BaseModel):
    workflows: list[WorkflowRecord]
    count: int


class SourceRecord(BaseModel):
    id: str = ""
    name: str = ""
    component: Optional[str] = None
    active: Optional[bool] = None
    created_at: Optional[str] = None
    raw: Optional[dict] = None


class SourceList(BaseModel):
    sources: list[SourceRecord]
    count: int


class SubscriptionRecord(BaseModel):
    id: str = ""
    emitter_id: str = ""
    listener_id: str = ""
    raw: Optional[dict] = None


class SubscriptionList(BaseModel):
    subscriptions: list[SubscriptionRecord]
    count: int


class EventRecord(BaseModel):
    id: str = ""
    emitted_at: Optional[str] = None
    raw: Optional[dict] = None


class EventList(BaseModel):
    events: list[EventRecord]
    count: int


class ConnectedAccountRecord(BaseModel):
    id: str = ""
    app: str = ""
    external_user_id: str = ""
    healthy: Optional[bool] = None
    dead: Optional[bool] = None
    created_at: Optional[str] = None
    raw: Optional[dict] = None


class ConnectedAccountList(BaseModel):
    accounts: list[ConnectedAccountRecord]
    count: int


class TriggerRecord(BaseModel):
    id: str = ""
    deployed: Optional[bool] = None
    app: Optional[str] = None
    external_user_id: Optional[str] = None
    raw: Optional[dict] = None


class TriggerList(BaseModel):
    triggers: list[TriggerRecord]
    count: int


class OverviewReport(BaseModel):
    connection_id: str
    label: str
    workflow_count: int
    source_count: int
    subscription_count: int
    connected_account_count: Optional[int] = None
    unhealthy_accounts: Optional[int] = None
    notes: list[str] = []


class DeleteResult(BaseModel):
    deleted: bool
    id: str


class GenericResult(BaseModel):
    ok: bool
    id: str = ""
    detail: Optional[dict] = None


class ConnectPipedreamResult(BaseModel):
    connected: bool
    connection_id: str = ""
    label: str = ""
    environment: str = "development"
    project_id: str = ""
    workflows_seen: int = 0
