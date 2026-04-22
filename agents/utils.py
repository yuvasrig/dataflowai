from __future__ import annotations

import json
import logging
import os
import re
from typing import Any, Callable

logger = logging.getLogger(__name__)


class StructuredOutputError(ValueError):
    pass


def extract_tool_args(response: Any) -> dict[str, Any] | None:
    tool_calls = getattr(response.choices[0].message, "tool_calls", None) or []
    for block in tool_calls:
        try:
            return json.loads(block.function.arguments)
        except (AttributeError, json.JSONDecodeError):
            logger.warning("Malformed tool-call arguments")
            return None
    return None


def fallback_parse_json(text: str | None) -> dict[str, Any] | None:
    if not text:
        return None
    cleaned = re.sub(r"```json|```", "", text).strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        logger.warning("Malformed fallback JSON")
        return None


def call_with_fallback(
    client: Any,
    messages: list[dict[str, str]],
    tool: dict[str, Any] | None,
    system: str,
    fallback_factory: Callable[[], dict[str, Any]] | None = None,
) -> dict[str, Any]:
    if client is None or not os.getenv("OPENAI_API_KEY") or tool is None:
        if fallback_factory is not None:
            return fallback_factory()
        raise StructuredOutputError("No model client or fallback factory configured")

    resp = client.chat.completions.create(
        model=os.getenv("OPENAI_MODEL", "gpt-4o"),
        messages=[{"role": "system", "content": system}, *messages],
        tools=[{"type": "function", "function": tool}],
        tool_choice={"type": "function", "function": {"name": tool["name"]}},
    )
    args = extract_tool_args(resp)
    if args:
        return args

    fallback_messages = [
        {"role": "system", "content": system},
        *messages,
        {"role": "assistant", "content": "I will respond with a JSON object only."},
        {
            "role": "user",
            "content": f"Return ONLY valid JSON matching: {json.dumps(tool['parameters'])}",
        },
    ]
    resp2 = client.chat.completions.create(
        model=os.getenv("OPENAI_MODEL", "gpt-4o"),
        messages=fallback_messages,
    )
    result = fallback_parse_json(resp2.choices[0].message.content)
    if result:
        return result
    if fallback_factory is not None:
        return fallback_factory()
    raise StructuredOutputError(f"Agent {tool['name']} failed structured output")

