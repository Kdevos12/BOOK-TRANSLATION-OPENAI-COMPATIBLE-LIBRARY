"""Thin wrapper over the ``openai`` SDK pointed at any OpenAI-compatible server.

Deliberately small: no LangChain/LiteLLM. A local endpoint is just a custom
``base_url``. Sliding context and glossary injection live in higher layers.
"""

from __future__ import annotations


class LLMClient:
    """One method that matters: ``complete(messages) -> str``."""

    def __init__(
        self,
        model: str,
        base_url: str | None = None,
        api_key: str | None = None,
        timeout: float = 60.0,
        max_retries: int = 3,
    ) -> None:
        raise NotImplementedError

    def complete(
        self,
        messages: list[dict],
        temperature: float = 0.2,
    ) -> str:
        """Send chat messages, return the assistant's text. Retries on transient errors."""
        raise NotImplementedError
