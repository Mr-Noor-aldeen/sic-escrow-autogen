"""A scripted ChatCompletionClient so the demo runs with no model API key.

The agents, tools and MCP calls are real AutoGen objects; only the model is
scripted. Pass `--gemini` to run_demo.py to use a real model client instead
(requires OPENAI_API_KEY or a model client of your choice), with the same agents.
"""

from __future__ import annotations

import asyncio
from typing import Any, AsyncGenerator, List, Sequence, Tuple

from autogen_core.models import (
    ChatCompletionClient,
    CreateResult,
    LLMMessage,
    ModelCapabilities,
    ModelInfo,
    RequestUsage,
)
from autogen_core.models._types import FunctionCall

MODEL_INFO: ModelInfo = {
    "vision": False,
    "function_calling": True,
    "json_output": False,
    "family": "unknown",
    "structured_output": False,
}


class ScriptedChatCompletionClient(ChatCompletionClient):
    """Emits a fixed list of tool calls, one per turn, then a closing sentence."""

    def __init__(self, plan: Sequence[Tuple[str, dict]], closing: str = "Done.") -> None:
        self._plan = list(plan)
        self._closing = closing
        self._usage = RequestUsage(prompt_tokens=0, completion_tokens=0)

    @property
    def model_info(self) -> ModelInfo:
        return MODEL_INFO

    @property
    def capabilities(self) -> ModelCapabilities:  # deprecated in AutoGen but still abstract
        return ModelCapabilities(vision=False, function_calling=True, json_output=False)

    def _turns_taken(self, messages: Sequence[LLMMessage]) -> int:
        # Every tool result AutoGen feeds back is one completed tool turn.
        return sum(1 for m in messages if getattr(m, "type", "") == "FunctionExecutionResultMessage")

    async def create(
        self,
        messages: Sequence[LLMMessage],
        *,
        tools: Sequence[Any] = [],
        json_output: Any = None,
        extra_create_args: dict[str, Any] = {},
        cancellation_token: Any = None,
    ) -> CreateResult:
        taken = self._turns_taken(messages)
        if taken < len(self._plan):
            name, args = self._plan[taken]
            call = FunctionCall(id=f"call_{taken}_{name}", name=name, arguments=__import__("json").dumps(args))
            return CreateResult(finish_reason="function_calls", content=[call], usage=self._usage, cached=False)
        return CreateResult(finish_reason="stop", content=self._closing, usage=self._usage, cached=False)

    async def create_stream(
        self,
        messages: Sequence[LLMMessage],
        *,
        tools: Sequence[Any] = [],
        json_output: Any = None,
        extra_create_args: dict[str, Any] = {},
        cancellation_token: Any = None,
    ) -> AsyncGenerator[Any, None]:
        result = await self.create(
            messages, tools=tools, json_output=json_output, extra_create_args=extra_create_args,
            cancellation_token=cancellation_token,
        )
        if isinstance(result.content, str):
            yield result.content
        yield result

    def actual_usage(self) -> RequestUsage:
        return self._usage

    def total_usage(self) -> RequestUsage:
        return self._usage

    def count_tokens(self, messages: Sequence[LLMMessage], *, tools: Sequence[Any] = []) -> int:
        return 0

    def remaining_tokens(self, messages: Sequence[LLMMessage], *, tools: Sequence[Any] = []) -> int:
        return 1_000_000

    async def close(self) -> None:
        return None
