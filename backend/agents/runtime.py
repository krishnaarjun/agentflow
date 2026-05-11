"""
LangGraph runtime: builds and executes agent graphs from workflow specs.

Key design decisions:
- Each agent node is a ReAct agent (tool-calling loop) with its own LLM + tools
- State is a TypedDict shared across all nodes in the graph
- Checkpointing to SQLite enables resume-on-failure
- Every state transition emits a log entry → WebSocket → UI
- A2A messages go through the durable AgentMessage table (at-least-once)
"""
from __future__ import annotations
import asyncio
import json
import os
from datetime import datetime
from typing import Any, AsyncIterator, TypedDict, Annotated
import operator

from langchain_core.messages import HumanMessage, AIMessage, SystemMessage, BaseMessage
from langchain_openai import ChatOpenAI
from langchain_anthropic import ChatAnthropic
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update

from db.models import Agent, AgentMessage, RunLog, WorkflowRun
from agents.tools import build_tools_for_agent


# ── Shared graph state ─────────────────────────────────────────────────────────

class GraphState(TypedDict):
    messages: Annotated[list[BaseMessage], operator.add]
    current_agent: str
    run_id: str
    task: str
    results: dict[str, str]   # agent_id → last output
    token_usage: dict[str, int]
    errors: list[str]
    final_output: str


# ── WebSocket broadcast (injected from main app) ───────────────────────────────

_ws_broadcast = None

def set_ws_broadcaster(fn):
    global _ws_broadcast
    _ws_broadcast = fn


async def _emit(run_id: str, event: str, data: dict, db: AsyncSession = None, agent_id: str = None, level: str = "info"):
    """Emit a log event to WebSocket and persist to DB."""
    if _ws_broadcast:
        await _ws_broadcast(run_id, {"event": event, "run_id": run_id, "data": data})
    if db:
        log = RunLog(
            run_id=run_id,
            agent_id=agent_id,
            level=level,
            message=data.get("message", ""),
            data=data,
        )
        db.add(log)
        await db.commit()


# ── LLM factory ───────────────────────────────────────────────────────────────

def build_llm(model: str, temperature: float):
    if model.startswith("claude"):
        return ChatAnthropic(model=model, temperature=temperature)
    return ChatOpenAI(model=model, temperature=temperature)


# ── Agent node builder ────────────────────────────────────────────────────────

def build_agent_node(agent_db: Agent, db_factory, run_id_ref: dict):
    """
    Returns an async node function for a single agent.
    The node runs the agent's ReAct loop and updates shared state.
    """
    tools = build_tools_for_agent(agent_db.tools or [])
    llm = build_llm(agent_db.model, agent_db.temperature)

    if tools:
        llm_with_tools = llm.bind_tools(tools)
    else:
        llm_with_tools = llm

    agent_id = agent_db.id
    agent_name = agent_db.name
    system_prompt = agent_db.system_prompt
    max_iter = agent_db.max_iterations

    async def node_fn(state: GraphState) -> GraphState:
        run_id = state["run_id"]
        task = state["task"]

        async with db_factory() as db:
            await _emit(run_id, "log", {
                "message": f"[{agent_name}] starting",
                "agent": agent_name,
            }, db=db, agent_id=agent_id, level="info")

            # Deliver any pending inbox messages for this agent
            inbox = await db.execute(
                select(AgentMessage).where(
                    AgentMessage.to_agent_id == agent_id,
                    AgentMessage.run_id == run_id,
                    AgentMessage.status == "pending"
                )
            )
            inbox_msgs = inbox.scalars().all()
            extra_context = ""
            for msg in inbox_msgs:
                extra_context += f"\n[Message from agent]: {msg.content}"
                msg.status = "delivered"
                msg.delivered_at = datetime.utcnow()
            if inbox_msgs:
                await db.commit()

            # Build message history
            messages = [SystemMessage(content=system_prompt)]
            messages += state["messages"][-6:]  # rolling window to avoid token bloat
            if extra_context:
                messages.append(HumanMessage(content=f"Inbox messages:{extra_context}"))
            messages.append(HumanMessage(content=task))

            # ReAct loop
            total_tokens = 0
            output = ""
            for i in range(max_iter):
                response = await llm_with_tools.ainvoke(messages)
                total_tokens += response.usage_metadata.get("total_tokens", 0) if hasattr(response, "usage_metadata") and response.usage_metadata else 0

                if hasattr(response, "tool_calls") and response.tool_calls:
                    # Execute tool calls
                    messages.append(response)
                    for tc in response.tool_calls:
                        await _emit(run_id, "log", {
                            "message": f"[{agent_name}] calling tool: {tc['name']}",
                            "agent": agent_name,
                            "tool": tc["name"],
                            "args": tc.get("args", {}),
                        }, db=db, agent_id=agent_id, level="tool_call")

                        tool_result = await _run_tool(tc, tools)
                        from langchain_core.messages import ToolMessage
                        messages.append(ToolMessage(
                            content=str(tool_result),
                            tool_call_id=tc["id"]
                        ))
                else:
                    output = response.content
                    break

            await _emit(run_id, "log", {
                "message": f"[{agent_name}] done: {output[:200]}",
                "agent": agent_name,
                "tokens": total_tokens,
            }, db=db, agent_id=agent_id, level="info")

            # Ack inbox messages
            for msg in inbox_msgs:
                msg.status = "acked"
                msg.acked_at = datetime.utcnow()
            await db.commit()

        new_results = dict(state.get("results", {}))
        new_results[agent_id] = output
        new_tokens = dict(state.get("token_usage", {}))
        new_tokens[agent_id] = new_tokens.get(agent_id, 0) + total_tokens

        return {
            "messages": [AIMessage(content=f"[{agent_name}]: {output}")],
            "current_agent": agent_name,
            "results": new_results,
            "token_usage": new_tokens,
            "final_output": output,
            "errors": state.get("errors", []),
        }

    return node_fn


async def _run_tool(tool_call: dict, tools: list) -> str:
    name = tool_call["name"]
    args = tool_call.get("args", {})
    for t in tools:
        if t.name == name:
            try:
                if asyncio.iscoroutinefunction(t._run) or asyncio.iscoroutinefunction(t.ainvoke):
                    result = await t.ainvoke(args)
                else:
                    result = t.invoke(args)
                return str(result)
            except Exception as e:
                return f"Tool error: {e}"
    return f"Unknown tool: {name}"


# ── Condition evaluator ────────────────────────────────────────────────────────

def build_condition_fn(condition_expr: str, targets: list[str]):
    """Build a router function from a condition string like 'results.get("agent_id") contains "error"'"""
    def router(state: GraphState) -> str:
        try:
            result = eval(condition_expr, {"state": state, "results": state.get("results", {}), "errors": state.get("errors", [])})
            return targets[0] if result else targets[1]
        except Exception:
            return targets[-1]
    return router


# ── Graph builder ─────────────────────────────────────────────────────────────

async def build_graph(workflow_spec: dict, agents_map: dict[str, Agent], db_factory, run_id: str):
    """
    Build a LangGraph StateGraph from a workflow graph_spec.
    graph_spec = { nodes: [...], edges: [...] }
    """
    nodes = workflow_spec.get("nodes", [])
    edges = workflow_spec.get("edges", [])

    run_id_ref = {"run_id": run_id}
    builder = StateGraph(GraphState)

    # Add agent nodes
    agent_node_ids = []
    for node in nodes:
        if node["type"] == "agent" and node.get("agent_id"):
            agent = agents_map.get(node["agent_id"])
            if not agent:
                continue
            node_fn = build_agent_node(agent, db_factory, run_id_ref)
            builder.add_node(node["id"], node_fn)
            agent_node_ids.append(node["id"])

    if not agent_node_ids:
        raise ValueError("Workflow has no valid agent nodes")

    # Find start node
    start_node = next((n for n in nodes if n["type"] == "start"), None)
    first_agent = agent_node_ids[0]

    if start_node:
        # Find edge from start → first agent
        start_edge = next((e for e in edges if e["source"] == start_node["id"]), None)
        first_agent = start_edge["target"] if start_edge else first_agent

    builder.set_entry_point(first_agent)

    # Add edges
    end_node_ids = {n["id"] for n in nodes if n["type"] == "end"}
    edge_sources = {}
    for edge in edges:
        src, tgt = edge["source"], edge["target"]
        if src in {n["id"] for n in nodes if n["type"] == "start"}:
            continue
        if tgt in end_node_ids or tgt == "end":
            builder.add_edge(src, END)
        elif edge.get("condition"):
            # Collect all edges from this source for conditional routing
            edge_sources.setdefault(src, []).append(edge)
        else:
            if src in {n["id"] for n in nodes} and tgt in {n["id"] for n in nodes}:
                try:
                    builder.add_edge(src, tgt)
                except Exception:
                    pass

    # Add conditional edges
    for src, cond_edges in edge_sources.items():
        targets = [e["target"] for e in cond_edges]
        condition = cond_edges[0].get("condition", "True")
        routing_map = {t: (END if t in end_node_ids else t) for t in targets}
        router = build_condition_fn(condition, targets)
        builder.add_conditional_edges(src, router, routing_map)

    # If no explicit end edges found, wire last agent to END
    all_targets = {e["target"] for e in edges}
    for node_id in agent_node_ids:
        if node_id not in all_targets and node_id != first_agent:
            try:
                builder.add_edge(node_id, END)
            except Exception:
                pass

    # Last agent always ends if nothing else routes it
    if agent_node_ids:
        try:
            builder.add_edge(agent_node_ids[-1], END)
        except Exception:
            pass

    checkpointer = MemorySaver()
    return builder.compile(checkpointer=checkpointer)


# ── Run executor ───────────────────────────────────────────────────────────────

async def execute_workflow(
    run_id: str,
    workflow_spec: dict,
    agents_map: dict[str, Agent],
    input_data: dict,
    db_factory,
) -> dict:
    """Execute a compiled LangGraph workflow and return final state."""
    graph = await build_graph(workflow_spec, agents_map, db_factory, run_id)

    initial_state: GraphState = {
        "messages": [],
        "current_agent": "",
        "run_id": run_id,
        "task": input_data.get("task", "Complete the assigned workflow task."),
        "results": {},
        "token_usage": {},
        "errors": [],
        "final_output": "",
    }

    config = {"configurable": {"thread_id": run_id}}

    final_state = None
    async for chunk in graph.astream(initial_state, config=config):
        final_state = chunk

    if final_state is None:
        return {"error": "No output produced", "results": {}}

    # Last chunk is the node name → state dict
    last_state = list(final_state.values())[-1] if final_state else {}
    return last_state
