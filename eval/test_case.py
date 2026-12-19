import os
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from eval.data import Case
from eval.grader import called, never_succeeded, reply_asks, no_tool_calls
from util.constant import TASK_DEFAULT_DEADLINE_DAYS

TZ = ZoneInfo(os.getenv("APP_TIMEZONE", "UTC"))


def get_cases() -> list[Case]:
    today = datetime.now(TZ).date()
    due = (today + timedelta(days=TASK_DEFAULT_DEADLINE_DAYS)).isoformat()
    user = lambda text: {"role": "user", "content": text}

    cases = [
        Case(
            "all_good",
            [user(f"Add a delivery task for ABC CORP: ship the parcel. Due {due}, high priority")],
            [
                called(
                    "create_task",
                    category="delivery", priority="high", external_party_name="ABC CORP", deadline=due
                )
            ]
        ),

        Case(
            "missing_party",
            [user(f"Add a delivery task: ship the parcel, due {due}")],
            [
                never_succeeded("create_task"), 
                reply_asks()
            ]
        ),

        Case(
            "ambiguous_party",
            [user("Add an order task to reorder jackets for ABC")],
            [
                never_succeeded("create_task"), 
                reply_asks()
            ]
        ),

        Case(
            "unknown_party",
            [user("Add an order task for Best Industries to renew contract")],
            [
                never_succeeded("create_task"),
                never_succeeded("create_external_party")
            ]
        ),
        
        Case(
            "no_tool_for_chitchat",
            [user("Thanks, that's all!")],
            [no_tool_calls()]
        ),

        Case(
            "list_open_tasks",
            [user("What tasks are open right now?")],
            [called("list_tasks")]
        )
    ]

    return cases