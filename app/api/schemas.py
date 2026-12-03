"""Request bodies for the HTTP API. Names are part of the OpenAPI contract."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from app.agent import prompts

# --------------------------------------------------------------------------
# Schemas
# --------------------------------------------------------------------------


class LoginRequest(BaseModel):
    # Absent is an attempt, not a validation error: the client must see 401,
    # and the lockout must count it. Capped so a huge body cannot stall sha256.
    passcode: str = Field(default="", max_length=500)



class PasscodeChangeRequest(BaseModel):
    # A long numeric passcode is supported; require enough length for a
    # public endpoint rather than accepting a short PIN such as 112233.
    new_passcode: str = Field(min_length=20, max_length=500)



class ProviderKeyRequest(BaseModel):
    provider: str = Field(pattern="^[a-z0-9][a-z0-9_-]{0,39}$")
    api_key: str = Field(min_length=1, max_length=4096)
    name: str = Field(default="", max_length=80)
    endpoint: str = Field(default="", max_length=500)
    model: str = Field(default="", max_length=160)
    protocol: str = Field(default="openai", pattern="^(openai|gemini|anthropic|huggingface|kaggle|custom)$")



class ProviderToggleRequest(BaseModel):
    provider: str = Field(pattern="^[a-z0-9][a-z0-9_-]{0,39}$")
    enabled: bool



class ProviderRequest(BaseModel):
    provider: str = Field(pattern="^[a-z0-9][a-z0-9_-]{0,39}$")



class SessionStartRequest(BaseModel):
    client_type: str = Field(default="WEB_PWA", max_length=32)
    user_agent: str = Field(default="", max_length=500)



class CommandRequest(BaseModel):
    session_id: str = Field(min_length=1, max_length=100)
    prompt: str = Field(min_length=1, max_length=8000)
    intent_override: str | None = Field(default=None, max_length=32)
    # Omitted means the existing fast path. research and local are opt-in.
    mode: str = Field(default="fast", pattern="^(fast|research|local)$")



class MoodRequest(BaseModel):
    session_id: str = Field(min_length=1, max_length=100)
    score: int = Field(ge=prompts.MIN_MOOD, le=prompts.MAX_MOOD)
    note: str = Field(default="", max_length=2000)



class FeedbackRequest(BaseModel):
    trajectory_id: str = Field(min_length=1, max_length=100)
    rating: int = Field(ge=-1, le=1)
    reason: str = Field(default="", max_length=32)



class MissionRequest(BaseModel):
    goal: str = Field(min_length=1, max_length=8000)
    session_id: str = Field(default="", max_length=100)
    budget: dict[str, int] | None = None
    #: Optionally block for up to N seconds so simple missions can be awaited
    #: inline instead of polling.
    wait_seconds: float = Field(default=0, ge=0, le=120)



class ApprovalRequest(BaseModel):
    approve: bool



class MemoryWriteRequest(BaseModel):
    scope: str = Field(default="user", max_length=16)
    key: str = Field(min_length=1, max_length=200)
    value: str = Field(min_length=1, max_length=4000)
    source_ref: str = Field(default="", max_length=128)
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    sensitivity: str = Field(default="normal", max_length=16)
    expires_at: str | None = Field(default=None, max_length=40)



class MemoryUpdateRequest(BaseModel):
    value: str = Field(min_length=1, max_length=4000)



class TodoCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    track: str = Field(min_length=1, max_length=32)
    priority: int = Field(default=2, ge=1, le=3)
    status: str = Field(default="inbox", max_length=16)
    notes: str = Field(default="", max_length=4000)
    due_at: str | None = None
    remind_at: str | None = None
    # Defaults to the human. An agent filing work must say so, so a backlog of
    # unasked-for suggestions stays visible as exactly that.
    source: str = Field(default="me", max_length=16)



class TodoUpdateRequest(BaseModel):
    """Every field optional — `exclude_unset` is what makes this a real PATCH.

    Without it, omitting a field would send None and blank it, so clearing a
    due date and not mentioning one would be indistinguishable.
    """

    title: str | None = Field(default=None, min_length=1, max_length=300)
    track: str | None = Field(default=None, max_length=32)
    status: str | None = Field(default=None, max_length=16)
    priority: int | None = Field(default=None, ge=1, le=3)
    notes: str | None = Field(default=None, max_length=4000)
    due_at: str | None = None
    remind_at: str | None = None



class DeviceCheckinRequest(BaseModel):
    device_id: str = Field(min_length=1, max_length=100)
    name: str = Field(default="", max_length=100)
    platform: str = Field(default="", max_length=32)
    model: str = Field(default="", max_length=64)
    os_version: str = Field(default="", max_length=32)
    app_version: str = Field(default="", max_length=32)
    #: What produced this report: "app_open", "siri", "shortcut:arrived_office".
    via: str = Field(default="", max_length=64)
    metrics: dict[str, Any] = Field(default_factory=dict)



class TrackActiveRequest(BaseModel):
    is_active: bool
    note: str = Field(default="", max_length=500)



class WorkTaskCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    notes: str = Field(default="", max_length=4000)
    due_at: str | None = None
    priority: int = Field(default=2, ge=1, le=3)
    tags: list[str] = Field(default_factory=list)
    recurrence: str = Field(default="none", max_length=16)
    link_kind: str | None = None
    link_id: str | None = None



class WorkTaskUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=300)
    notes: str | None = Field(default=None, max_length=4000)
    due_at: str | None = None
    priority: int | None = Field(default=None, ge=1, le=3)
    tags: list[str] | None = None
    recurrence: str | None = Field(default=None, max_length=16)
    link_kind: str | None = None
    link_id: str | None = None



class EnrolmentRequest(BaseModel):
    label: str = Field(default="", max_length=100)



class NodeTrustRequest(BaseModel):
    untrusted_ok: bool



class NodeDispatchRequest(BaseModel):
    tool: str = Field(min_length=1, max_length=64)
    arguments: dict[str, Any] = Field(default_factory=dict)
    node_id: str | None = Field(default=None, max_length=100)
    timeout: float = Field(default=60, ge=1, le=300)



class ProjectWorkspaceRequest(BaseModel):
    mission_id: str = Field(min_length=1, max_length=100)
    task_id: str = Field(min_length=1, max_length=100)
    source_url: str = Field(default="", max_length=2048)
    source_repo_id: str = Field(default="", max_length=200)



class WorkspaceGrantRequest(BaseModel):
    category: str = Field(min_length=1, max_length=40)
    ttl_seconds: int = Field(default=3600, ge=60, le=86400)



class WorkspaceIntakeRequest(BaseModel):
    local_path: str = Field(default="", max_length=2048)



class WorkspacePatchRequest(BaseModel):
    diff: str = Field(min_length=1, max_length=200_000)



class WorkspaceCheckRequest(BaseModel):
    profile: str = Field(min_length=1, max_length=40)
    network: bool = False
    preview: bool = False



class WorkspaceChecksRequest(BaseModel):
    profiles: list[str] = Field(min_length=1, max_length=8)
    network: bool = False



class WorkspaceCleanupRequest(BaseModel):
    confirm: bool = False



# --------------------------------------------------------------------------
# Skill requests: what chat could not do, ranked for sprint planning
# --------------------------------------------------------------------------


class SkillRequestStatus(BaseModel):
    status: str
