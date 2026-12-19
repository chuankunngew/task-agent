import anthropic
import logging
import os
from datetime import datetime
from dotenv import load_dotenv
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from data_model.task.tool_use import (
    create_task_tool, run_create_task, get_tasks_tool, run_get_task, update_task_tool, run_update_task
)
from data_model.external_party.tool_use import (
    create_external_party_tool, run_create_external_party, search_external_parties_tool, run_search_external_party,
    get_external_party_tool, run_get_external_party, update_external_party_tool, run_update_external_party
)
from lib.ai_model.agent import Agent
from lib.ai_model.skill_registry import SkillRegistry
from lib.ai_model.tool_registry import ToolRegistry
from lib.ai_model.usage import Usage
from util.system_prompt import system_message
from util.constant import MAX_TOKEN, MAX_TURNS

load_dotenv(override=True)
logger = logging.getLogger(__name__)

MODEL = "claude-sonnet-5-5"

def _env_flag(name: str, default: bool = False) -> bool:
    return os.environ.get(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}

def _get_today_date() -> str:
    TZ = ZoneInfo(os.getenv("APP_TIMEZONE", "UTC"))
    today = datetime.now(TZ).date()

    return f"Today's date is {today.isoformat()} (isoformat, in {TZ})."

def _register_tools(tool_registry: ToolRegistry):
    tool_registry.register(create_task_tool, run_create_task)
    tool_registry.register(update_task_tool, run_update_task)
    tool_registry.register(get_tasks_tool, run_get_task)

    tool_registry.register(create_external_party_tool, run_create_external_party)
    tool_registry.register(search_external_parties_tool, run_search_external_party)
    tool_registry.register(update_external_party_tool, run_update_external_party)
    tool_registry.register(get_external_party_tool, run_get_external_party)

def build_agent() -> Agent:
    def prompt() -> str:
        parts = (system_message, skills.index_text(), _get_today_date())
        return "\n\n".join(p for p in parts if p)

    tool_registry = ToolRegistry()
    _register_tools(tool_registry)

    skills = SkillRegistry.from_dir(Path(__file__).resolve().parents[2] / "skill")
    if skills.names():
        tool_registry.register(skills.tool_schema(), lambda tool_input: skills.load(tool_input.get("name", "")))

    client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"), timeout=30.0, max_retries=2)
    return Agent(client, MODEL, prompt, tool_registry, Usage(), _env_flag("LLM_CACHE"), MAX_TURNS, MAX_TOKEN)

def conversational_response():
    messages: list[dict] = []
    agent: Agent = build_agent()

    while True:
        user_input = input("You: ").strip()
        if user_input.lower() in ["exit", "quit"]:
            print("Exiting the conversation.")
            break

        messages.append({"role": "user", "content": user_input})
        print("Assistant:", agent.run_turn(messages))