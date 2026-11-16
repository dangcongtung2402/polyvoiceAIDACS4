from typing import Any, Protocol

import httpx

from app.core.config import Settings
from app.core.exceptions import ProviderError, ServiceConfigurationError


class JSONCompletionProvider(Protocol):
    async def complete_json(self, *, system: str, prompt: str) -> dict[str, Any]: ...


class OpenAICompatibleProvider:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    async def complete_json(self, *, system: str, prompt: str) -> dict[str, Any]:
        if not self._settings.llm_configured:
            raise ServiceConfigurationError(
                "AI assistant is not configured. Missing: "
                + ", ".join(self._settings.missing_llm_variables())
            )
        url = f"{self._settings.LLM_BASE_URL.rstrip('/')}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self._settings.LLM_API_KEY}",
            "Content-Type": "application/json",
        }
        body = {
            "model": self._settings.LLM_MODEL,
            "temperature": 0,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
        }
        try:
            async with httpx.AsyncClient(timeout=self._settings.LLM_TIMEOUT_SECONDS) as client:
                response = await client.post(url, headers=headers, json=body)
                response.raise_for_status()
                payload = response.json()
            content = payload["choices"][0]["message"]["content"]
            import json

            result = json.loads(content)
            if not isinstance(result, dict):
                raise ValueError("AI JSON response must be an object")
            return result
        except ServiceConfigurationError:
            raise
        except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError) as error:
            raise ProviderError(f"AI provider request failed: {error}") from error
