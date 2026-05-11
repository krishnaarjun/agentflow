"""
AgentFlow FastAPI backend.
Routes:
  GET/POST/PUT/DELETE /api/agents
  GET/POST            /api/workflows
  POST                /api/workflows/{id}/run
  GET                 /api/runs/{id}
  GET                 /api/runs (list)
  GET                 /api/messages
  GET                 /api/templates
  WS                  /ws/{run_id}
"""
import asyncio
import json
import logging
import os
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Optional

from dotenv import load_dotenv
load_dotenv()

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Depends, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from db.session import init_db, get_db, AsyncSessionLocal
from db.models import Agent, Workflow, WorkflowRun, AgentMessage, RunLog
from models.schemas import (
    AgentCreate, AgentUpdate, AgentOut,
    WorkflowCreate, WorkflowOut,
    RunCreate, RunOut, RunLogOut,
    MessageOut,
)
from agents.runtime import execute_workflow, set_ws_broadcaster
from agents.templates import TEMPLATES
from messaging.telegram_bot import start_bot, stop_bot, set_run_workflow_fn

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ── WebSocket connection manager ───────────────────────────────────────────────

class ConnectionManager:
    def __init__(self):
        self.connections: dict[str, list[WebSocket]] = {}

    async def connect(self, run_id: str, ws: WebSocket):
        await ws.accept()
        self.connections.setdefault(run_id, []).append(ws)

    def disconnect(self, run_id: str, ws: WebSocket):
        self.connections.get(run_id, []).remove(ws) if ws in self.connections.get(run_id, []) else None

    async def broadcast(self, run_id: str, data: dict):
        dead = []
        for ws in self.connections.get(run_id, []):
            try:
                await ws.send_json(data)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(run_id, ws)


manager = ConnectionManager()


# ── Workflow runner (shared by API + Telegram) ─────────────────────────────────

async def run_workflow_task(run_id: str, workflow_id: str, input_data: dict):
    async with AsyncSessionLocal() as db:
        run_result = await db.execute(select(WorkflowRun).where(WorkflowRun.id == run_id))
        run = run_result.scalar_one_or_none()
        if not run:
            return

        wf_result = await db.execute(select(Workflow).where(Workflow.id == workflow_id))
        workflow = wf_result.scalar_one_or_none()
        if not workflow:
            return

        # Load all agents referenced in graph
        agent_ids = [
            n.get("agent_id")
            for n in workflow.graph_spec.get("nodes", [])
            if n.get("type") == "agent" and n.get("agent_id")
        ]
        agents_result = await db.execute(select(Agent).where(Agent.id.in_(agent_ids)))
        agents = {a.id: a for a in agents_result.scalars().all()}

        run.status = "running"
        run.started_at = datetime.utcnow()
        await db.commit()

        await manager.broadcast(run_id, {"event": "status", "run_id": run_id, "data": {"status": "running"}})

    try:
        final_state = await execute_workflow(
            run_id=run_id,
            workflow_spec=workflow.graph_spec,
            agents_map=agents,
            input_data=input_data,
            db_factory=AsyncSessionLocal,
        )

        async with AsyncSessionLocal() as db:
            run_result = await db.execute(select(WorkflowRun).where(WorkflowRun.id == run_id))
            run = run_result.scalar_one_or_none()
            total_tokens = sum(final_state.get("token_usage", {}).values())
            run.status = "success"
            run.output_data = {
                "results": final_state.get("results", {}),
                "final_output": final_state.get("final_output", ""),
            }
            run.total_tokens = total_tokens
            run.total_cost_usd = total_tokens * 0.000002  # rough estimate
            run.finished_at = datetime.utcnow()
            await db.commit()

        await manager.broadcast(run_id, {
            "event": "status", "run_id": run_id,
            "data": {"status": "success", "output": final_state.get("final_output", "")}
        })
        return final_state

    except Exception as e:
        logger.exception(f"Workflow run {run_id} failed")
        async with AsyncSessionLocal() as db:
            run_result = await db.execute(select(WorkflowRun).where(WorkflowRun.id == run_id))
            run = run_result.scalar_one_or_none()
            if run:
                run.status = "failed"
                run.error = str(e)
                run.finished_at = datetime.utcnow()
                await db.commit()
        await manager.broadcast(run_id, {"event": "status", "run_id": run_id, "data": {"status": "failed", "error": str(e)}})
        return {"error": str(e), "results": {}, "final_output": ""}


async def run_workflow_by_id(workflow_id: str, input_data: dict) -> dict:
    """Called by Telegram bot to trigger a workflow."""
    async with AsyncSessionLocal() as db:
        run = WorkflowRun(workflow_id=workflow_id, input_data=input_data)
        db.add(run)
        await db.commit()
        await db.refresh(run)
        run_id = run.id
    return await run_workflow_task(run_id, workflow_id, input_data)


# ── App lifecycle ──────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    # Seed templates
    async with AsyncSessionLocal() as db:
        for tmpl in TEMPLATES:
            exists = await db.execute(select(Workflow).where(Workflow.template_name == tmpl["template_name"]))
            if not exists.scalar_one_or_none():
                db.add(Workflow(**tmpl))
        await db.commit()

    set_ws_broadcaster(manager.broadcast)
    set_run_workflow_fn(run_workflow_by_id)
    bot = await start_bot()

    yield

    await stop_bot()


app = FastAPI(title="AgentFlow API", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── WebSocket ──────────────────────────────────────────────────────────────────

@app.websocket("/ws/{run_id}")
async def websocket_endpoint(run_id: str, ws: WebSocket):
    await manager.connect(run_id, ws)
    try:
        while True:
            await ws.receive_text()  # keep alive
    except WebSocketDisconnect:
        manager.disconnect(run_id, ws)


# ── Agent routes ───────────────────────────────────────────────────────────────

@app.get("/api/agents", response_model=list[AgentOut])
async def list_agents(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Agent).order_by(desc(Agent.created_at)))
    return result.scalars().all()


@app.post("/api/agents", response_model=AgentOut)
async def create_agent(body: AgentCreate, db: AsyncSession = Depends(get_db)):
    agent = Agent(**body.model_dump())
    db.add(agent)
    await db.commit()
    await db.refresh(agent)
    return agent


@app.get("/api/agents/{agent_id}", response_model=AgentOut)
async def get_agent(agent_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Agent).where(Agent.id == agent_id))
    agent = result.scalar_one_or_none()
    if not agent:
        raise HTTPException(404, "Agent not found")
    return agent


@app.put("/api/agents/{agent_id}", response_model=AgentOut)
async def update_agent(agent_id: str, body: AgentUpdate, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Agent).where(Agent.id == agent_id))
    agent = result.scalar_one_or_none()
    if not agent:
        raise HTTPException(404, "Agent not found")
    for k, v in body.model_dump().items():
        setattr(agent, k, v)
    agent.updated_at = datetime.utcnow()
    await db.commit()
    await db.refresh(agent)
    return agent


@app.delete("/api/agents/{agent_id}")
async def delete_agent(agent_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Agent).where(Agent.id == agent_id))
    agent = result.scalar_one_or_none()
    if not agent:
        raise HTTPException(404, "Agent not found")
    await db.delete(agent)
    await db.commit()
    return {"ok": True}


# ── Workflow routes ────────────────────────────────────────────────────────────

@app.get("/api/workflows", response_model=list[WorkflowOut])
async def list_workflows(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Workflow).order_by(desc(Workflow.created_at)))
    return result.scalars().all()


@app.get("/api/templates", response_model=list[WorkflowOut])
async def list_templates(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Workflow).where(Workflow.is_template == True))
    return result.scalars().all()


@app.post("/api/workflows", response_model=WorkflowOut)
async def create_workflow(body: WorkflowCreate, db: AsyncSession = Depends(get_db)):
    wf = Workflow(**body.model_dump())
    db.add(wf)
    await db.commit()
    await db.refresh(wf)
    return wf


@app.get("/api/workflows/{wf_id}", response_model=WorkflowOut)
async def get_workflow(wf_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Workflow).where(Workflow.id == wf_id))
    wf = result.scalar_one_or_none()
    if not wf:
        raise HTTPException(404, "Workflow not found")
    return wf


@app.post("/api/workflows/{wf_id}/run")
async def trigger_run(wf_id: str, body: RunCreate, background_tasks: BackgroundTasks, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Workflow).where(Workflow.id == wf_id))
    wf = result.scalar_one_or_none()
    if not wf:
        raise HTTPException(404, "Workflow not found")

    run = WorkflowRun(workflow_id=wf_id, input_data=body.input_data)
    db.add(run)
    await db.commit()
    await db.refresh(run)

    background_tasks.add_task(run_workflow_task, run.id, wf_id, body.input_data)
    return {"run_id": run.id, "status": "started"}


# ── Run routes ────────────────────────────────────────────────────────────────

@app.get("/api/runs", response_model=list[RunOut])
async def list_runs(workflow_id: Optional[str] = None, db: AsyncSession = Depends(get_db)):
    q = select(WorkflowRun).order_by(desc(WorkflowRun.created_at)).limit(50)
    if workflow_id:
        q = q.where(WorkflowRun.workflow_id == workflow_id)
    result = await db.execute(q.options(selectinload(WorkflowRun.logs)))
    return result.scalars().all()


@app.get("/api/runs/{run_id}", response_model=RunOut)
async def get_run(run_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(WorkflowRun)
        .where(WorkflowRun.id == run_id)
        .options(selectinload(WorkflowRun.logs))
    )
    run = result.scalar_one_or_none()
    if not run:
        raise HTTPException(404, "Run not found")
    return run


# ── Message routes ─────────────────────────────────────────────────────────────

@app.get("/api/messages", response_model=list[MessageOut])
async def list_messages(run_id: Optional[str] = None, db: AsyncSession = Depends(get_db)):
    q = select(AgentMessage).order_by(desc(AgentMessage.created_at)).limit(100)
    if run_id:
        q = q.where(AgentMessage.run_id == run_id)
    result = await db.execute(q)
    return result.scalars().all()


@app.get("/api/health")
async def health():
    return {"status": "ok", "version": "1.0.0"}
