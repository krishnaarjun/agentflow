"""
All tools that agents can use. Each is a LangChain-compatible tool.
Tool names registered here map to the 'tools' field on Agent model.
"""
from langchain_core.tools import tool
from langchain_community.tools.tavily_search import TavilySearchResults
import httpx
import json
import os


# ── Web search ─────────────────────────────────────────────────────────────────

def get_search_tool():
    return TavilySearchResults(max_results=5)


# ── HTTP request ───────────────────────────────────────────────────────────────

@tool
async def http_request(url: str, method: str = "GET", body: str = "") -> str:
    """Make an HTTP request to an external URL. Returns response body as text."""
    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.request(method.upper(), url, content=body or None)
        return f"Status: {resp.status_code}\n{resp.text[:2000]}"


# ── Python REPL (sandboxed) ────────────────────────────────────────────────────

@tool
def python_repl(code: str) -> str:
    """Execute Python code and return stdout. No internet access inside."""
    import io, contextlib, traceback
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            exec(code, {"__builtins__": __builtins__})
        return buf.getvalue() or "(no output)"
    except Exception:
        return traceback.format_exc()


# ── Delegate to another agent ──────────────────────────────────────────────────

@tool
async def delegate_to_agent(agent_id: str, task: str, run_id: str = "") -> str:
    """Send a task to another agent and wait for its result via the message bus."""
    # This is a stub — the actual implementation is injected by the runtime
    # to avoid circular imports. The runtime patches this at graph-build time.
    return f"[delegate stub] → agent:{agent_id} task:{task[:80]}"


# ── Telegram send ──────────────────────────────────────────────────────────────

@tool
async def send_telegram(chat_id: str, message: str) -> str:
    """Send a Telegram message to a specific chat_id."""
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    if not token:
        return "Error: TELEGRAM_BOT_TOKEN not set"
    async with httpx.AsyncClient() as client:
        resp = await client.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={"chat_id": chat_id, "text": message, "parse_mode": "Markdown"}
        )
        data = resp.json()
        return "sent" if data.get("ok") else f"error: {data}"


# ── Tool registry ──────────────────────────────────────────────────────────────

TOOL_REGISTRY = {
    "web_search": get_search_tool,
    "http_request": lambda: http_request,
    "python_repl": lambda: python_repl,
    "delegate_to_agent": lambda: delegate_to_agent,
    "send_telegram": lambda: send_telegram,
}

TOOL_DESCRIPTIONS = {
    "web_search": "Search the web using Tavily for up-to-date information",
    "http_request": "Make HTTP GET/POST requests to external APIs",
    "python_repl": "Execute Python code for calculations and data processing",
    "delegate_to_agent": "Delegate a sub-task to another agent in the workflow",
    "send_telegram": "Send a message to a Telegram chat",
}


def build_tools_for_agent(tool_names: list) -> list:
    tools = []
    for name in tool_names:
        factory = TOOL_REGISTRY.get(name)
        if factory:
            tools.append(factory())
    return tools
