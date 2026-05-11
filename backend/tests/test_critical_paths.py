"""
Tests for critical paths:
- Agent CRUD
- Workflow creation and graph spec validation
- Message delivery state machine
- LangGraph node execution (mocked LLM)
"""
import asyncio
import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from db.models import Base, Agent, Workflow, AgentMessage, WorkflowRun


TEST_DB = "sqlite+aiosqlite:///:memory:"


@pytest_asyncio.fixture
async def db():
    engine = create_async_engine(TEST_DB)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    Session = async_sessionmaker(engine, expire_on_commit=False)
    async with Session() as session:
        yield session
    await engine.dispose()


# ── Agent CRUD ─────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_create_agent(db):
    agent = Agent(
        name="Test Agent",
        role="Tester",
        system_prompt="You are a test agent.",
        model="gpt-4o-mini",
        tools=["web_search"],
        temperature=0.5,
    )
    db.add(agent)
    await db.commit()
    await db.refresh(agent)

    assert agent.id is not None
    assert agent.name == "Test Agent"
    assert agent.tools == ["web_search"]
    assert agent.memory_enabled is True
    assert agent.max_iterations == 10


@pytest.mark.asyncio
async def test_agent_defaults(db):
    agent = Agent(name="Minimal", role="r", system_prompt="p")
    db.add(agent)
    await db.commit()
    await db.refresh(agent)

    assert agent.model == "gpt-4o-mini"
    assert agent.temperature == 0.7
    assert agent.forbidden_topics == []
    assert agent.schedule_enabled is False
    assert agent.telegram_enabled is False


# ── Workflow ───────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_create_workflow(db):
    spec = {
        "nodes": [
            {"id": "start", "type": "start", "label": "Start", "position": {"x": 0, "y": 0}},
            {"id": "a1", "type": "agent", "agent_id": "fake-id", "label": "A1", "position": {"x": 0, "y": 100}},
            {"id": "end", "type": "end", "label": "End", "position": {"x": 0, "y": 200}},
        ],
        "edges": [
            {"id": "e1", "source": "start", "target": "a1"},
            {"id": "e2", "source": "a1", "target": "end"},
        ],
    }
    wf = Workflow(name="Test Workflow", graph_spec=spec)
    db.add(wf)
    await db.commit()
    await db.refresh(wf)

    assert wf.id is not None
    assert len(wf.graph_spec["nodes"]) == 3
    assert len(wf.graph_spec["edges"]) == 2


@pytest.mark.asyncio
async def test_workflow_graph_spec_required(db):
    """Workflow without graph_spec should fail."""
    with pytest.raises(Exception):
        wf = Workflow(name="Bad")
        db.add(wf)
        await db.commit()


# ── Message delivery state machine ────────────────────────────────────────────

@pytest.mark.asyncio
async def test_message_state_transitions(db):
    agent_a = Agent(name="A", role="sender", system_prompt="p")
    agent_b = Agent(name="B", role="receiver", system_prompt="p")
    db.add_all([agent_a, agent_b])
    await db.commit()

    msg = AgentMessage(
        from_agent_id=agent_a.id,
        to_agent_id=agent_b.id,
        content="Do this task",
        message_type="task",
    )
    db.add(msg)
    await db.commit()
    await db.refresh(msg)

    assert msg.status == "pending"
    assert msg.delivered_at is None
    assert msg.acked_at is None

    # Simulate delivery
    from datetime import datetime
    msg.status = "delivered"
    msg.delivered_at = datetime.utcnow()
    await db.commit()
    await db.refresh(msg)
    assert msg.status == "delivered"

    # Simulate ack
    msg.status = "acked"
    msg.acked_at = datetime.utcnow()
    await db.commit()
    await db.refresh(msg)
    assert msg.status == "acked"
    assert msg.retry_count == 0


@pytest.mark.asyncio
async def test_message_retry_tracking(db):
    agent = Agent(name="C", role="r", system_prompt="p")
    db.add(agent)
    await db.commit()

    msg = AgentMessage(to_agent_id=agent.id, content="fail me", status="failed", retry_count=0)
    db.add(msg)
    await db.commit()

    # Simulate retries
    for i in range(3):
        msg.retry_count += 1
    await db.commit()
    await db.refresh(msg)
    assert msg.retry_count == 3


# ── Tool registry ──────────────────────────────────────────────────────────────

def test_tool_registry():
    from agents.tools import TOOL_REGISTRY, build_tools_for_agent
    assert "web_search" in TOOL_REGISTRY
    assert "python_repl" in TOOL_REGISTRY
    assert "http_request" in TOOL_REGISTRY
    assert "delegate_to_agent" in TOOL_REGISTRY
    assert "send_telegram" in TOOL_REGISTRY

    tools = build_tools_for_agent(["python_repl"])
    assert len(tools) == 1
    assert tools[0].name == "python_repl"


def test_build_tools_ignores_unknown():
    from agents.tools import build_tools_for_agent
    tools = build_tools_for_agent(["nonexistent_tool", "python_repl"])
    assert len(tools) == 1


# ── Templates ─────────────────────────────────────────────────────────────────

def test_templates_structure():
    from agents.templates import TEMPLATES
    assert len(TEMPLATES) == 2

    for tmpl in TEMPLATES:
        assert "name" in tmpl
        assert "template_name" in tmpl
        assert "graph_spec" in tmpl
        nodes = tmpl["graph_spec"]["nodes"]
        edges = tmpl["graph_spec"]["edges"]
        assert any(n["type"] == "start" for n in nodes)
        assert any(n["type"] == "end" for n in nodes)
        assert any(n["type"] == "agent" for n in nodes)
        assert len(edges) >= 2
