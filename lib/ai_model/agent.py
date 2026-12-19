import anthropic
import logging
import os
from typing import Any, Callable

from lib.ai_model.tool_registry import ToolRegistry
from lib.ai_model.usage import Usage


logger = logging.getLogger(__name__)


class Agent:
    def __init__(
        self,
        client: anthropic.Anthropic,
        model: str,
        system_prompt: Callable[[], str],      # a function, so it is rebuilt per call ("today" is never stale)
        tools: ToolRegistry,
        usage: Usage,
        use_cache: bool = True,
        max_steps: int = 8,
        max_tokens: int = 1000,
    ) -> None:
        self.client, self.model, self.system_prompt = client, model, system_prompt
        self.tools, self.usage, self.use_cache = tools, usage, use_cache
        self.max_steps, self.max_tokens = max_steps, max_tokens

    def _get_cache_config(self) -> dict[str, Any]:
        cache_ttl = os.getenv("CACHE_TTL", "5m")

        cache_config: dict[str, Any] = dict()
        if self.use_cache:
            logger.info(f"prompt caching is {'enabled' if self.use_cache else 'disabled'}, cache_ttl={cache_ttl}")
            cache_config["cache_control"] = {"type": "ephemeral", **({"ttl": "1h"} if cache_ttl == "1h" else {})}

        return cache_config

    def _log_usage(self, usage: Usage):
        self.usage.add(usage)
        logger.info(self.usage)

    def _get_fallback_message(self):
        return "Sorry, I could not finish that. Please try again."

    def run_turn(self, messages: list[dict]) -> str:
        for _ in range(self.max_steps):
            resp = self.client.messages.create(
                model=self.model, max_tokens=self.max_tokens, system=self.system_prompt(), 
                tools=self.tools, messages=messages, **self._get_cache_config
            )
            messages.append({"role": "assistant", "content": resp.content})
            self._log_usage(Usage.from_api(resp.usage))

            if resp.stop_reason != "tool_use":
                text = "".join(b.text for b in resp.content if b.type == "text")
                return text or self._get_fallback_message()

            results = []
            for block in resp.content:
                if block.type != "tool_use":
                    continue

                try:
                    content, is_error = self.tools.run(block.name, block.input)
                except Exception as e:
                    content, is_error = f"Tool failed: {type(e).__name__}", True
                results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": content,
                    "is_error": is_error
                })
            messages.append({"role": "user", "content": results})

        logger.warning(f"max_steps={self.max_steps} reached")
        messages.append({"role": "assistant", "content": [{"type": "text", "text": self._get_fallback_message()}]})
        return self._get_fallback_message()