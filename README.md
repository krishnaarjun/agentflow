# AgentFlow — AI Agent Orchestration Platform

A platform for creating, configuring, and orchestrating AI agents into collaborative multi-agent workflows, with a visual workflow builder, real-time monitoring, and Telegram integration.

---

## Quick Start

```bash
git clone <repo>
cd agentflow
chmod +x setup.sh && ./setup.sh

# Fill in backend/.env, then:
cd backend && source .venv/bin/activate && uvicorn main:app --reload
# In a second terminal:
cd frontend && npm run dev
```

Open **http://localhost:5173**

---

## Architecture

```
┌─────────────────────────────────────────────────────┐
│                    React UI (Vite)                   │
│  Agents CRUD │ React Flow Builder │ Live Monitor     │
└──────────────────────┬──────────────────────────────┘
                       │ REST + WebSocket
┌──────────────────────▼──────────────────────────────┐
│              FastAPI Orchestration Layer              │
│  /api/agents  /api/workflows  /api/runs  /ws/{id}   │
│  APScheduler (cron) │ BackgroundTasks               │
└──────┬───────────────────────────┬──────────────────┘
       │                           │
┌──────▼──────────────┐   ┌────────▼────────────────┐
│  LangGraph Runtime  │   │    SQLite (aiosqlite)    │
│  StateGraph         │   │  agents · workflows      │
│  Checkpointing      │   │  runs · messages · logs  │
│  ReAct loop / tools │   │  agent_memory            │
└──────┬──────────────┘   └─────────────────────────┘
       │
┌──────▼──────────────────────────────────────────────┐
│              Durable Message Bus                     │
│  agent_messages table: pending→delivered→acked      │
│  At-least-once delivery with retry tracking         │
└──────┬──────────────────────────────────────────────┘
       │
┌──────▼──────────────┐
│   Telegram Bot      │
│ python-telegram-bot │
│ polling / webhook   │
└─────────────────────┘
```

---

## Runtime Choice: LangGraph

**Why LangGraph over CrewAI or AutoGen:**

| Concern | LangGraph | CrewAI | AutoGen |
|---|---|---|---|
| Configurable dimensions | Full schema control via StateGraph | Role + tools + memory | Code-heavy config |
| Time to working workflow | Medium (graph wiring) | Fast | Slow |
| Task completion rate | **Best** — checkpoint+resume on failure | No resume on fail | Retry via config |
| A2A message reliability | **Best** — explicit state transitions | In-memory passing | Chat-based, lossy |
| Async / FastAPI | **Native async-first** | Sync-heavy internally | Via asyncio |

LangGraph's `StateGraph` makes every inter-agent state transition explicit and persisted, which is the key primitive for both **task completion rate** (resume from checkpoint) and **A2A reliability** (messages are DB rows, not function calls).

---

## Language & Stack Choice

**Python** backend — best ecosystem for LangGraph, LangChain, and Telegram bots. Native async with asyncio integrates cleanly with FastAPI.

**React + Vite** frontend — React Flow for the drag-and-drop workflow builder requires React. Zustand for lightweight state management, Tailwind for styling.

**SQLite** — zero-setup local persistence. The spec requires single-command local setup; SQLite requires no separate process. Easily swappable to PostgreSQL by changing `DATABASE_URL`.

---

## Configurable Dimensions Per Agent

Each agent exposes 14 configurable dimensions:

| Dimension | Field | Description |
|---|---|---|
| Identity | `name`, `role` | Human-readable label and role description |
| Intelligence | `system_prompt` | Full system prompt |
| Model | `model` | gpt-4o, claude-3-5-sonnet, etc. |
| Temperature | `temperature` | 0.0–1.0 creativity control |
| Tools | `tools` | web_search, http_request, python_repl, delegate, telegram |
| Memory | `memory_enabled` | Persistent cross-run memory in DB |
| Iteration limit | `max_iterations` | Max ReAct loop steps |
| Token budget | `max_tokens_per_run` | Hard token cap per execution |
| Schedule | `schedule_cron`, `schedule_enabled` | APScheduler cron expression |
| Channel | `telegram_enabled`, `telegram_chat_id` | Telegram binding |
| Guardrails | `forbidden_topics` | Topics to refuse |
| Interaction rules | `interaction_rules` | JSON dict of custom rules |
| Skills | `skills` | Skill tags for capability routing |

---

## Agent-to-Agent Message Reliability

The naive approach (direct async function calls between agents) fails silently: if a receiving agent is mid-execution, the message is lost. AgentFlow uses a **durable inbox pattern**:

1. Sender writes a row to `agent_messages` with `status=pending`
2. Each agent node, on startup, queries its inbox for pending messages
3. Messages are marked `delivered`, then `acked` after the agent processes them
4. Failed deliveries increment `retry_count` — visible in the Monitor UI

This gives at-least-once delivery with full observability.

---

## Pre-Built Templates

**Research & Report** (`research_report`)
> Researcher → Writer
> The Researcher uses `web_search` to gather information. The Writer transforms findings into a structured markdown report.

**Triage & Respond** (`triage_respond`)
> Triage → (complex) Specialist | (simple) Quick Responder
> The Triage agent classifies the request. Complex queries go to a Specialist with web search; simple ones go to a Quick Responder. Both send results via `send_telegram`.

---

## Adding New Workflow Templates

1. Open `backend/agents/templates.py`
2. Add a dict to the `TEMPLATES` list following the existing schema
3. Restart the backend — templates are seeded on startup automatically

---

## Adding New Messaging Channels

1. Create `backend/messaging/<channel>_bot.py` with `start_bot()` / `stop_bot()` / a message handler
2. Register `start_bot` / `stop_bot` in `main.py`'s lifespan context
3. Add a `<channel>_enabled` field to the `Agent` model and migration
4. Optionally add a `send_<channel>` tool in `backend/agents/tools.py`

---

## Tests

```bash
cd backend
source .venv/bin/activate
pytest tests/ -v
```

Key test coverage:
- Agent CRUD lifecycle
- Workflow creation and graph spec validation
- Message delivery state machine
- LangGraph node execution (mocked LLM)

---

## Environment Variables

| Variable | Required | Description |
|---|---|---|
| `OPENAI_API_KEY` | One of these | OpenAI API key |
| `ANTHROPIC_API_KEY` | One of these | Anthropic API key |
| `TELEGRAM_BOT_TOKEN` | Yes | From @BotFather |
| `TAVILY_API_KEY` | Optional | For web_search tool |
| `DATABASE_URL` | Optional | Defaults to `sqlite+aiosqlite:///./agentflow.db` |
| `CORS_ORIGINS` | Optional | Defaults to `http://localhost:5173` |
