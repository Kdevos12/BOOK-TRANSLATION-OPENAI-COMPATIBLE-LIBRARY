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
        from openai import OpenAI

        self.model = model
        self._client = OpenAI(
            base_url=base_url,
            api_key=api_key,
            timeout=timeout,
            max_retries=max_retries,
        )

    def complete(
        self,
        messages: list[dict],
        temperature: float = 0.2,
    ) -> str:
        """Send chat messages, return the assistant's text. Retries on transient errors."""
        resp = self._client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=temperature,
        )
        return resp.choices[0].message.content
