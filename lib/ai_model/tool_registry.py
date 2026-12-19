import logging
from typing import Any, Callable


logger = logging.getLogger(__name__)
Handler = Callable[[dict[str, Any]], tuple[str, bool]]

class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, tuple[dict[str, Any], Handler]] = {}

    def register(self, schema: dict[str, Any], handler: Handler) -> None:
        self._tools[schema["name"]] = (schema, handler)

    def schemas(self) -> list[dict[str, Any]]:
        return [schema for schema, _ in self._tools.values()]

    def run(self, name: str, tool_input: dict[str, Any]) -> tuple[str, bool]:
        tool = self._tools.get(name)
        if tool is None:
            return f"Unknown tool: {name}", True
        try:
            return tool[1](tool_input)
        except Exception as e:
            logger.exception("Tool %s crashed", name)
            return f"Tool failed: {type(e).__name__}", True