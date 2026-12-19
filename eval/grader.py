from typing import Any
from eval.data import Grader, Run


def _same(actual, expected) -> bool:
    return actual is not None and str(actual).strip().lower() == str(expected).strip().lower()

def called(tool: str, **inputs: Any) -> Grader:
    def check(run: Run) -> str | None:
        for call in run.tool_calls:
            if (
                call.name == tool 
                and not call.is_error 
                and all(_same(call.input.get(k), v) for k, v in inputs.items())
            ):
                return None
        
        summary = [(call.name, call.input, "error" if call.is_error else "ok") for call in run.tool_calls]
        return f"expected a successful {tool} call with {inputs}. Calls were {summary}"
    
    return check

def never_succeeded(tool: str) -> Grader:
    def check(run: Run) -> str | None:
        bad = [call.input for call in run.tool_calls if call.name == tool and not call.is_error]
        return f"{tool} succeeded but should not have: {bad}" if bad else None
    
    return check

def no_tool_calls() -> Grader:
    def check(run: Run) -> str | None:
        called_tools = [call.name for call in run.tool_calls]
        return f"expected no tool calls, got {called_tools}" if run.tool_calls else None
    
    return check

def reply_asks() -> Grader:
    def check(run: Run) -> str | None:
        return None if "?" in run.reply else f"reply is not a question: {run.reply[:120]!r}"
    
    return check