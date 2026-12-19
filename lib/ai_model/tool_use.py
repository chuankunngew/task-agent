from __future__ import annotations
import json
import logging
from data_model.external_party.tool_use import openai_insert_external_party, openai_get_external_party, openai_update_external_party

logger = logging.getLogger(__name__)

openai_tools = {
    "insert_external_party": openai_insert_external_party,
    "get_external_party": openai_get_external_party,
    "update_external_party": openai_update_external_party
}

def openAI_function_calls(messages: list[dict[str, str]], item):
    messages = openai_tools[item.name](messages, item)

    return messages
