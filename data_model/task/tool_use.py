import json
import logging

from data_model.task.operation import insert_task, get_tasks, update_task
from data_model.task.model import (
    TaskCreate, TaskFilter, TaskUpdate, UpdateTaskInput, TaskPriority, TaskStatus, TaskCategory
)

from lib.postgres.connection import NotFoundError
from util.constant import TASK_REQUEST_LIMIT, TASK_REQUEST_MAX

from pydantic import ValidationError

logger = logging.getLogger(__name__)

create_task_tool = {
    "name": "create_task",
    "description": (
       "Create a task from user's message. Use it only when the user clearly asks to create or record a task. "
       "If the external party is missing or unclear, ask user instead of guessing."
    ),
    "input_schema": TaskCreate.model_json_schema(),
}

def run_create_task(tool_input: dict) -> tuple[str, bool]:
    try:
        data = TaskCreate.model_validate(tool_input)
        task = insert_task(data)
    except ValidationError as e:
        problem = "; ".join(f"{'.'.join(map(str, err['loc']))}: {err['msg']}" for err in e.errors())
        return (
            f"Invalid input: {problem}. If a value is missing or unclear, ask the user instead of guessing."
        ), True
    except NotFoundError as e:
        return f"{e}. Use search_external_parties to find the exact name, or ask the user.", True
    return task.model_dump_json(), False

get_tasks_tool = {
    "name": "list_tasks",
    "description": (
        "List existing tasks, optionally filtered by status, priority or category. "
        "Use it when the user asks what tasks exist or are open, or wants to look at tasks before changing one. "
        "By default COMPLETED tasks are NOT included; pass status=completed to see them. "
        "Results are sorted by deadline, then priority (high first). It cannot filter by date or by external party. "
        "Returns a JSON list with id, description, status, priority, category, deadline and external party. "
        "If the list is empty, tell the user there are no matching tasks."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "status": {
                "type": "string", "enum": [ts.value for ts in TaskStatus], 
                "description": "The status of tasks requested. This is optional."
            },
            "priority": {
                "type": "string", "enum": [tp.value for tp in TaskPriority], 
                "description": "The priority of tasks requested. This is optional."
            },
            "category": {
                "type": "string", "enum": [tc.value for tc in TaskCategory], 
                "description": "The category of tasks requested. This is optional."
            },
            "limit": {
                "type": "integer", "minimum": 1, "maximum": TASK_REQUEST_MAX,
                "description": f"The maximum number of tasks to request. If not provided, default to {TASK_REQUEST_LIMIT}."
            },
        }
    },
}

assert set(get_tasks_tool["input_schema"]["properties"]) == set(TaskFilter.model_fields), "schema and TaskFilter differ"

def run_get_task(tool_input: dict) -> tuple[str, bool]:
    try:
        data = TaskFilter.model_validate(tool_input)
    except ValidationError as e:
        problem = "; ".join(f"{'.'.join(map(str, err['loc']))}: {err['msg']}" for err in e.errors())
        return (
            f"Invalid input: {problem}. If a value is missing or unclear, ask the user instead of guessing."
        ), True

    logger.info(f"Searching tasks with status={data.status}, priority={data.priority}, category={data.category}, limit={data.limit}")
    tasks = get_tasks(status=data.status, priority=data.priority, category=data.category, limit=data.limit)
    rows = []
    for t in tasks:
        row = t.model_dump(mode="json", exclude={"external_party_id"})
        row["deadline"] = t.deadline.isoformat()
        rows.append(row)
    return json.dumps(rows, indent=2, ensure_ascii=False), False

update_task_tool = {
    "name": "update_task",
    "description": (
        "Change fields of an existing task. Provide task_id (find it with get_task first; never guess an id) "
        "and ONLY the fields that should change: everything you omit stays as it is, and a field cannot be "
        "cleared. external_party_name must be the exact name of an existing party (look it up with "
        "search_external_parties). Returns the updated task."
    ),
    "input_schema": UpdateTaskInput.model_json_schema()
}

def run_update_task(tool_input: dict) -> tuple[str, bool]:
    try:
        inp = UpdateTaskInput.model_validate(tool_input)
        patch = TaskUpdate.model_validate(inp.model_dump(exclude={"task_id"}))
        task = update_task(inp.task_id, patch)
    except ValidationError as e:
        problem = "; ".join(f"{'.'.join(map(str, err['loc']))}: {err['msg']}" for err in e.errors())
        return (
            f"Invalid input: {problem}. If a value is missing or unclear, ask the user instead of guessing."
        ), True
    except ValueError as e:
        return f"{e}. Pass at least one field to change.", True
    except NotFoundError as e:
        return f"{e}. Ask user to provide an existing task to update.", True

    row = task.model_dump(mode="json", exclude={"external_party_id"})
    row["deadline"] = task.deadline.isoformat()
    return json.dumps(row, indent=2, ensure_ascii=False), False