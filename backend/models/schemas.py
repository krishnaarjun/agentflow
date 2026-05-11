from pydantic import BaseModel, Field
from typing import Optional, List, Any, Dict
from datetime import datetime


# ── Agent schemas ──────────────────────────────────────────────────────────────

class AgentCreate(BaseModel):
    name: str
    role: str
    system_prompt: str
    model: str = "gpt-4o-mini"
    tools: List[str] = []
    memory_enabled: bool = True
    max_iterations: int = 10
    temperature: float = 0.7
    schedule_cron: Optional[str] = None
    schedule_enabled: bool = False
    telegram_enabled: bool = False
    telegram_chat_id: Optional[str] = None
    max_tokens_per_run: int = 4000
    forbidden_topics: List[str] = []
    interaction_rules: Dict[str, Any] = {}
    skills: List[str] = []


class AgentUpdate(AgentCreate):
    pass


class AgentOut(AgentCreate):
    id: str
    created_at: datetime
    updated_at: datetime
    model_config = {"from_attributes": True}


# ── Workflow schemas ───────────────────────────────────────────────────────────

class GraphNode(BaseModel):
    id: str
    type: str  # "agent" | "start" | "end" | "condition"
    agent_id: Optional[str] = None
    label: str
    position: Dict[str, float] = {}
    data: Dict[str, Any] = {}


class GraphEdge(BaseModel):
    id: str
    source: str
    target: str
    label: Optional[str] = None
    condition: Optional[str] = None  # python expression evaluated on state


class GraphSpec(BaseModel):
    nodes: List[GraphNode]
    edges: List[GraphEdge]


class WorkflowCreate(BaseModel):
    name: str
    description: Optional[str] = None
    graph_spec: Dict[str, Any]
    is_template: bool = False
    template_name: Optional[str] = None


class WorkflowOut(WorkflowCreate):
    id: str
    created_at: datetime
    updated_at: datetime
    model_config = {"from_attributes": True}


# ── Run schemas ────────────────────────────────────────────────────────────────

class RunCreate(BaseModel):
    input_data: Dict[str, Any] = {}


class RunLogOut(BaseModel):
    id: str
    run_id: str
    agent_id: Optional[str]
    level: str
    message: str
    data: Dict[str, Any]
    created_at: datetime
    model_config = {"from_attributes": True}


class RunOut(BaseModel):
    id: str
    workflow_id: str
    status: str
    input_data: Dict[str, Any]
    output_data: Dict[str, Any]
    error: Optional[str]
    total_tokens: int
    total_cost_usd: float
    started_at: Optional[datetime]
    finished_at: Optional[datetime]
    created_at: datetime
    logs: List[RunLogOut] = []
    model_config = {"from_attributes": True}


# ── Message schemas ────────────────────────────────────────────────────────────

class MessageOut(BaseModel):
    id: str
    run_id: Optional[str]
    from_agent_id: Optional[str]
    to_agent_id: str
    content: str
    message_type: str
    status: str
    created_at: datetime
    delivered_at: Optional[datetime]
    acked_at: Optional[datetime]
    model_config = {"from_attributes": True}


# ── WebSocket event ────────────────────────────────────────────────────────────

class WSEvent(BaseModel):
    event: str  # "log" | "status" | "message" | "token_usage"
    run_id: str
    data: Dict[str, Any]
