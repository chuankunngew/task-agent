from dataclasses import dataclass
from typing import Callable, Any


@dataclass
class ToolCall:
    name: str
    input: dict[str, Any]
    content: str
    is_error: bool

@dataclass
class Run:
    reply: str
    tool_calls: list[ToolCall]

Grader = Callable[[Run], str | None]

@dataclass
class Case:
    name: str
    messages: list[dict[str, Any]]
    graders: list[Grader]