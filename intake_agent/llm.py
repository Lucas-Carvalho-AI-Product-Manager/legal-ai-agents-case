"""Thin LLM client layer: Claude when ANTHROPIC_API_KEY is set, offline mock otherwise."""

from __future__ import annotations

import json
import os
from typing import Protocol


class LLM(Protocol):
    def complete(self, system: str, prompt: str) -> str: ...


class ClaudeLLM:
    def __init__(self, model: str | None = None, max_tokens: int = 256) -> None:
        try:
            import anthropic
        except ImportError as exc:  # pragma: no cover
            raise RuntimeError("Install the 'anthropic' package: pip install -r requirements.txt") from exc
        self._client = anthropic.Anthropic()
        self.model = model or os.getenv("CLAUDE_MODEL", "claude-sonnet-5-5")
        self.max_tokens = max_tokens

    def complete(self, system: str, prompt: str) -> str:  # pragma: no cover - network
        msg = self._client.messages.create(
            model=self.model,
            max_tokens=self.max_tokens,
            system=system,
            messages=[{"role": "user", "content": prompt}],
        )
        return "".join(block.text for block in msg.content if block.type == "text")


class MockLLM:
    """Deterministic offline stand-in: never guesses, always answers 'unknown'."""

    def complete(self, system: str, prompt: str) -> str:
        return json.dumps({"case_type": "unknown"})


def get_llm() -> LLM:
    return ClaudeLLM() if os.getenv("ANTHROPIC_API_KEY") else MockLLM()
