import copy
import json
import logging
import time
from dataclasses import asdict
from pathlib import Path
from typing import Any, Callable
from unittest import mock

from eval.data import Case, Run, ToolCall
from eval.test_case import get_cases
from lib.ai_model import model_call
from lib.ai_model.usage import Usage

logger = logging.getLogger(__name__)

TRIALS = 1
ALL_PARTIES = {"ABC CORP": "client", "ABC Trading": "supplier", "Premium LTD": "client"}
FAKE_OPEN_TASKS = [{
    "id": 1, "description": "Ship the parcel", "status": "pending", "priority": "high",
    "category": "delivery", "deadline": "2026-12-31T23:59:59+00:00", "external_party": {"name": "Premium LTD"},
}]


def _search_parties(tool_input: dict[str, Any]) -> tuple[str, bool]:
    input_value = next((str(value) for value in tool_input.values() if isinstance(value, str)), "").strip().upper()
    rows = [{"name": name, "category": category, "status": "active"} for name, category in ALL_PARTIES.items() if input_value in name]
    
    return json.dumps(rows), False


def _create_task(tool_input: dict[str, Any]) -> tuple[str, bool]:
    party = str(tool_input.get("external_party_name", "")).strip().upper()

    if not party:
        return (
            "Invalid input: external_party_name (Field required). "
            "If a value is missing or unclear, ask the user instead of guessing"
        ), True
    
    if party not in ALL_PARTIES:
        return f"External party not found: {party}. Use search_external_parties to find the exact name, or ask the user.", True
    
    return json.dumps({"id": 2, "external_party": {"name": party}}), False


def _create_party(tool_input: dict[str, Any]) -> tuple[str, bool]:
    name = str(tool_input.get("name", "")).strip().upper()

    if name in ALL_PARTIES:
        return "Record already exists", True
    
    return json.dumps({"id": 5, "name": name}), False


def _list_tasks(tool_input: dict[str, Any]) -> tuple[str, bool]:
    return json.dumps(FAKE_OPEN_TASKS), False


def _update_task(tool_input: dict[str, Any]) -> tuple[str, bool]:
    if str(tool_input.get("task_id")) != "1":
        return f"Task not found: {tool_input.get('task_id')}. Use list_tasks to find the right id.", True
    
    return json.dumps({**FAKE_OPEN_TASKS[0], "status": tool_input.get("status", "pending")}), False


FAKE_TOOLS: dict[str, Callable[[dict[str, Any]], tuple[str, bool]]] = {
    "search_external_parties": _search_parties,
    "create_task": _create_task,
    "create_external_party": _create_party,
    "list_tasks": _list_tasks,
    "update_task": _update_task,
}


def make_fake_dispatch(calls: list[ToolCall]) -> Callable[[str, dict], tuple[str, bool]]:
    def fake_dispatch(name: str, tool_input: dict) -> tuple[str, bool]:
        handler = FAKE_TOOLS.get(name)
        content, is_error = handler(tool_input) if handler else (f"Tool {name} is not available in this eval", True)
        calls.append(ToolCall(name, tool_input, content, is_error))
        return content, is_error
    return fake_dispatch


def run_trial(case: Case, usage: Usage) -> Run:
    calls: list[ToolCall] = []
    with mock.patch.object(model_call, "dispatch", make_fake_dispatch(calls)):    # undone when the block ends
        reply = model_call.run_turn(copy.deepcopy(case.messages), usage)
    return Run(reply, calls)

def main():
    print(f"model={model_call.MODEL} trials={TRIALS}\n")

    log_dir = Path("eval_result")
    log_dir.mkdir(exist_ok=True)
    log_file = log_dir / f"{time.strftime('%Y%m%d-%H%M%S')}.jsonl"

    total_usage = Usage()
    total_run = total_passed = 0

    for case in get_cases():
        passed = 0
        problems: list[str] = []

        for trial in range(TRIALS):
            usage = Usage()
            try:
                run = run_trial(case, usage)
                failures = [message for message in (grader(run) for grader in case.graders) if message]
            except Exception as e:
                run, failures = Run("", []), [f"error: {e!r}"]

            total_usage.add(usage)
            trial_passed = not failures
            passed += trial_passed
            problems += [message for message in failures if message not in problems]

            with log_file.open("a", encoding="utf-8") as f:
                f.write(
                    json.dumps({
                        "case": case.name, "trial": trial, "passed": trial_passed, "failures": failures,
                        "reply": run.reply, "tool_calls": [asdict(call) for call in run.tool_calls]
                    }, ensure_ascii=False)
                )
                f.write("\n")

        total_run += TRIALS
        total_passed += passed

    print(f"total trial runs: {total_run}, total trial passed: {total_passed}\n")
    print(f"tokens used for eval: {total_usage}")

if __name__ == "__main__":
    main()