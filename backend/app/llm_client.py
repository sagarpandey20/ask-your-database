"""Talks to the AI provider.

The rest of the app only knows about LLMClient, so the provider can be changed
here (or in .env) without touching any other file.
"""

import re
from functools import lru_cache
from typing import Protocol

from openai import APITimeoutError, OpenAI, OpenAIError, RateLimitError

from app.config import Settings, get_settings


CODE_BLOCK = re.compile(r"```(?:\w+)?\s*(.*?)```", re.DOTALL)


def remove_code_block(reply: str) -> str:
    """The AI often wraps its reply in ```sql ... ```, which is not part of it."""
    match = CODE_BLOCK.search(reply)
    return (match.group(1) if match else reply).strip()


class LLMError(Exception):
    """The AI call failed. The message is safe to show to the user."""


class LLMClient(Protocol):
    """Anything with this method can be used as our AI, including a fake in tests."""

    def complete(self, instructions: str, message: str) -> str: ...


class OpenAICompatibleClient:
    """Works with Gemini, Groq, OpenAI and others that share the same format."""

    def __init__(self, settings: Settings) -> None:
        self._model = settings.llm_model
        self._reasoning_effort = settings.llm_reasoning_effort
        self._client = OpenAI(
            api_key=settings.llm_api_key.get_secret_value(),
            base_url=settings.llm_base_url,
            timeout=settings.llm_timeout_seconds,
            max_retries=1,
        )

    def complete(self, instructions: str, message: str) -> str:
        try:
            response = self._client.chat.completions.create(
                model=self._model,
                reasoning_effort=self._reasoning_effort,
                messages=[
                    {"role": "system", "content": instructions},
                    {"role": "user", "content": message},
                ],
            )
        except RateLimitError as error:
            raise LLMError("The free AI limit was reached. Please wait a minute.") from error
        except APITimeoutError as error:
            raise LLMError("The AI took too long to answer. Please try again.") from error
        except OpenAIError as error:
            raise LLMError("The AI service is not available right now.") from error

        content = response.choices[0].message.content if response.choices else None
        if not content:
            raise LLMError("The AI returned an empty answer. Please try again.")
        return content.strip()


@lru_cache
def get_llm_client() -> LLMClient:
    """Create the client once and reuse it."""
    return OpenAICompatibleClient(get_settings())
