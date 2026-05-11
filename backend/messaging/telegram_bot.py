import asyncio
import logging
import os
from datetime import datetime

from telegram import Update
from telegram.ext import Application, MessageHandler, CommandHandler, filters, ContextTypes

from sqlalchemy import select
from db.models import Agent, Workflow, WorkflowRun
from db.session import AsyncSessionLocal

logger = logging.getLogger(__name__)

_app: Application = None
_run_workflow_fn = None


def set_run_workflow_fn(fn):
    global _run_workflow_fn
    _run_workflow_fn = fn


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = str(update.effective_chat.id)
    user_name = update.effective_user.first_name or "there"

    # Auto-save chat_id to all telegram-enabled agents that don't have one yet
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(Agent).where(Agent.telegram_enabled == True)
        )
        agents = result.scalars().all()
        updated = []
        for agent in agents:
            if not agent.telegram_chat_id:
                agent.telegram_chat_id = chat_id
                updated.append(agent.name)
        if updated:
            await db.commit()

    msg = (
        f"👋 Hi {user_name}! *AgentFlow Bot* is ready.\n\n"
        f"📋 Your chat ID: `{chat_id}`\n\n"
    )
    if updated:
        msg += f"✅ Auto-linked to agent(s): {', '.join(updated)}\n\n"
    msg += "Send any message to interact with your configured agent."

    await update.message.reply_text(msg, parse_mode="Markdown")


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.message.text:
        return

    chat_id = str(update.effective_chat.id)
    user_text = update.message.text

    async with AsyncSessionLocal() as db:
        # Find agent matching this chat_id first, then any telegram-enabled agent
        result = await db.execute(
            select(Agent).where(Agent.telegram_enabled == True).limit(1)
        )
        agent = result.scalar_one_or_none()

        if not agent:
            await update.message.reply_text(
                "No agent configured for Telegram yet.\n"
                "Go to the AgentFlow UI → create an agent → enable Telegram."
            )
            return

        # Auto-link chat_id if not set
        if not agent.telegram_chat_id:
            agent.telegram_chat_id = chat_id
            await db.commit()

        await update.message.reply_text(
            f"⚙️ Processing with *{agent.name}*...",
            parse_mode="Markdown"
        )

        wf_result = await db.execute(
            select(Workflow).where(Workflow.name == f"telegram_{agent.id}").limit(1)
        )
        workflow = wf_result.scalar_one_or_none()

        if not workflow:
            workflow = Workflow(
                name=f"telegram_{agent.id}",
                description=f"Auto-created Telegram workflow for {agent.name}",
                graph_spec={
                    "nodes": [
                        {"id": "start", "type": "start", "label": "Start", "position": {"x": 0, "y": 0}},
                        {"id": agent.id, "type": "agent", "agent_id": agent.id, "label": agent.name, "position": {"x": 0, "y": 100}},
                        {"id": "end", "type": "end", "label": "End", "position": {"x": 0, "y": 200}},
                    ],
                    "edges": [
                        {"id": "e1", "source": "start", "target": agent.id},
                        {"id": "e2", "source": agent.id, "target": "end"},
                    ],
                },
            )
            db.add(workflow)
            await db.commit()
            await db.refresh(workflow)

    if _run_workflow_fn:
        try:
            result = await _run_workflow_fn(
                workflow_id=workflow.id,
                input_data={"task": user_text, "telegram_chat_id": chat_id},
            )
            output = result.get("final_output", "Task completed.")
            if len(output) > 4000:
                output = output[:3990] + "...(truncated)"
            await update.message.reply_text(output or "Done.", parse_mode="Markdown")
        except Exception as e:
            logger.exception("Error running workflow from Telegram")
            await update.message.reply_text(f"❌ Error: {str(e)[:200]}")
    else:
        await update.message.reply_text("Runtime not ready yet. Try again in a moment.")


async def start_bot() -> Application | None:
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    if not token:
        logger.warning("TELEGRAM_BOT_TOKEN not set — Telegram bot disabled")
        return None

    global _app
    _app = Application.builder().token(token).build()
    _app.add_handler(CommandHandler("start", start_command))
    _app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    await _app.initialize()
    await _app.start()
    await _app.updater.start_polling(drop_pending_updates=True)
    logger.info("Telegram bot started")
    return _app


async def stop_bot():
    global _app
    if _app:
        await _app.updater.stop()
        await _app.stop()
        await _app.shutdown()
