from datetime import datetime
from sqlalchemy import Column, String, Text, Boolean, DateTime, Integer, Float, ForeignKey, JSON
from sqlalchemy.orm import DeclarativeBase, relationship
import uuid


def gen_id():
    return str(uuid.uuid4())


class Base(DeclarativeBase):
    pass


class Agent(Base):
    __tablename__ = "agents"

    id = Column(String, primary_key=True, default=gen_id)
    name = Column(String(100), nullable=False)
    role = Column(String(200), nullable=False)
    system_prompt = Column(Text, nullable=False)
    model = Column(String(100), default="gpt-4o-mini")
    tools = Column(JSON, default=list)
    memory_enabled = Column(Boolean, default=True)
    max_iterations = Column(Integer, default=10)
    temperature = Column(Float, default=0.7)
    # Scheduling
    schedule_cron = Column(String(100), nullable=True)
    schedule_enabled = Column(Boolean, default=False)
    # Channel binding
    telegram_enabled = Column(Boolean, default=False)
    telegram_chat_id = Column(String(100), nullable=True)
    # Guardrails
    max_tokens_per_run = Column(Integer, default=4000)
    forbidden_topics = Column(JSON, default=list)
    # Interaction rules
    interaction_rules = Column(JSON, default=dict)
    # Skills
    skills = Column(JSON, default=list)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    messages_in = relationship("AgentMessage", foreign_keys="AgentMessage.to_agent_id", back_populates="to_agent")
    messages_out = relationship("AgentMessage", foreign_keys="AgentMessage.from_agent_id", back_populates="from_agent")
    runs = relationship("WorkflowRun", secondary="workflow_run_agents", back_populates="agents")


class Workflow(Base):
    __tablename__ = "workflows"

    id = Column(String, primary_key=True, default=gen_id)
    name = Column(String(100), nullable=False)
    description = Column(Text, nullable=True)
    graph_spec = Column(JSON, nullable=False)  # nodes + edges for React Flow + LangGraph
    is_template = Column(Boolean, default=False)
    template_name = Column(String(100), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    runs = relationship("WorkflowRun", back_populates="workflow")


class WorkflowRun(Base):
    __tablename__ = "workflow_runs"

    id = Column(String, primary_key=True, default=gen_id)
    workflow_id = Column(String, ForeignKey("workflows.id"), nullable=False)
    status = Column(String(50), default="pending")  # pending|running|success|failed|cancelled
    input_data = Column(JSON, default=dict)
    output_data = Column(JSON, default=dict)
    error = Column(Text, nullable=True)
    total_tokens = Column(Integer, default=0)
    total_cost_usd = Column(Float, default=0.0)
    started_at = Column(DateTime, nullable=True)
    finished_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    workflow = relationship("Workflow", back_populates="runs")
    agents = relationship("Agent", secondary="workflow_run_agents", back_populates="runs")
    logs = relationship("RunLog", back_populates="run", order_by="RunLog.created_at")
    messages = relationship("AgentMessage", back_populates="run")


class WorkflowRunAgent(Base):
    __tablename__ = "workflow_run_agents"
    run_id = Column(String, ForeignKey("workflow_runs.id"), primary_key=True)
    agent_id = Column(String, ForeignKey("agents.id"), primary_key=True)


class AgentMessage(Base):
    """Durable inbox-based message bus for agent-to-agent communication."""
    __tablename__ = "agent_messages"

    id = Column(String, primary_key=True, default=gen_id)
    run_id = Column(String, ForeignKey("workflow_runs.id"), nullable=True)
    from_agent_id = Column(String, ForeignKey("agents.id"), nullable=True)
    to_agent_id = Column(String, ForeignKey("agents.id"), nullable=False)
    content = Column(Text, nullable=False)
    message_type = Column(String(50), default="task")  # task|result|broadcast|telegram
    status = Column(String(50), default="pending")  # pending|delivered|acked|failed
    retry_count = Column(Integer, default=0)
    msg_metadata = Column(JSON, default=dict)
    created_at = Column(DateTime, default=datetime.utcnow)
    delivered_at = Column(DateTime, nullable=True)
    acked_at = Column(DateTime, nullable=True)

    from_agent = relationship("Agent", foreign_keys=[from_agent_id], back_populates="messages_out")
    to_agent = relationship("Agent", foreign_keys=[to_agent_id], back_populates="messages_in")
    run = relationship("WorkflowRun", back_populates="messages")


class RunLog(Base):
    """Real-time log entries streamed to UI via WebSocket."""
    __tablename__ = "run_logs"

    id = Column(String, primary_key=True, default=gen_id)
    run_id = Column(String, ForeignKey("workflow_runs.id"), nullable=False)
    agent_id = Column(String, nullable=True)
    level = Column(String(20), default="info")  # info|warning|error|tool_call|agent_msg
    message = Column(Text, nullable=False)
    data = Column(JSON, default=dict)
    created_at = Column(DateTime, default=datetime.utcnow)

    run = relationship("WorkflowRun", back_populates="logs")


class AgentMemory(Base):
    """Persistent memory per agent, keyed by context."""
    __tablename__ = "agent_memory"

    id = Column(String, primary_key=True, default=gen_id)
    agent_id = Column(String, ForeignKey("agents.id"), nullable=False)
    memory_key = Column(String(200), nullable=False)
    content = Column(Text, nullable=False)
    importance = Column(Float, default=1.0)
    created_at = Column(DateTime, default=datetime.utcnow)
    last_accessed = Column(DateTime, default=datetime.utcnow)
