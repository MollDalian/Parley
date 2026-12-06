"""Cloud providers that run on the user's own API key.

The address of every vendor is fixed here: a client chooses a name from this
list, never a URL, so a key cannot be redirected to another server. Keys arrive
with each request and are never stored or logged by the backend.
"""

from __future__ import annotations

import json
import re
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any

import httpx

from .providers import LLMProvider, OpenAIProvider, ProviderError, check_status

ANTHROPIC_VERSION = "2026-10-21"
FALLBACK_BETA = "server-side-fallback-2026-07-01"
# Models for which the API can retry a declined request on another model.
FALLBACK_MODELS = (
    "claude-fable-5-2",
    "claude-fable-5-1",
    "claude-opus-5",
    "claude-sonnet-5",
)

# Printable ASCII without spaces: anything else cannot be sent in a header.
KEY_PATTERN = re.compile(r"[\x21-\x7e]{8,512}")


@dataclass(frozen=True)
class CloudSpec:
    """What differs between vendors."""

    name: str
    label: str
    base_url: str
    key_url: str
    default_model: str
    max_tokens: int = 4096
    token_field: str = "max_tokens"  # noqa: S105 - JSON field name, not a secret
    send_temperature: bool = True
    # Route that fails on a bad key, when the model list is public.
    verify_path: str | None = None
    # Models that accept less than `max_tokens`, and their limit.
    small_models: str = ""
    small_max_tokens: int = 4096
    # Which entries of the model list can be used for chat.
    include: str = ""
    exclude: str = ""


CLOUD_SPECS: dict[str, CloudSpec] = {
    spec.name: spec
    for spec in (
        CloudSpec(
            name="anthropic",
            label="Anthropic",
            base_url="https://api.anthropic.com/v1",
            key_url="https://platform.claude.com/settings/keys",
            default_model="claude-opus-5-5",
            # Thinking counts towards the limit, so leave room for the answer.
            max_tokens=16_000,
        ),
        CloudSpec(
            # "openai" is already taken by the OpenAI-compatible server from .env.
            name="openai-cloud",
            label="OpenAI",
            base_url="https://api.openai.com/v1",
            key_url="https://platform.openai.com/api-keys",
            default_model="gpt-4o-mini",
            max_tokens=16_000,
            # Reasoning models reject `max_tokens` and a custom temperature.
            token_field="max_completion_tokens",  # noqa: S106 - JSON field name, not a secret
            send_temperature=False,
            small_models=r"^(gpt-3\.5|gpt-4(-|$)|gpt-4o-2024-05-13)",
            include=r"^(gpt-|chatgpt-|o\d)",
            # "pro", "codex" and "deep-research" models only work on the Responses API.
            exclude=r"audio|realtime|transcribe|tts|image|search|instruct|embedding|moderation"
            r"|codex|deep-research|-pro(-|$)",
        ),
        CloudSpec(
            name="google",
            label="Google Gemini",
            base_url="https://generativelanguage.googleapis.com/v1beta/openai",
            key_url="https://aistudio.google.com/apikey",
            default_model="gemini-2.5-flash",
            max_tokens=8192,
            include=r"^gemini",
            exclude=r"embedding|image|tts|audio|live",
        ),
        CloudSpec(
            name="mistral",
            label="Mistral",
            base_url="https://api.mistral.ai/v1",
            key_url="https://console.mistral.ai/api-keys",
            default_model="mistral-small-latest",
            exclude=r"embed|moderation|ocr|transcribe",
        ),
        CloudSpec(
            name="groq",
            label="Groq",
            base_url="https://api.groq.com/openai/v1",
            key_url="https://console.groq.com/keys",
            default_model="llama-3.3-70b-versatile",
            exclude=r"whisper|tts|guard",
        ),
        CloudSpec(
            name="openrouter",
            label="OpenRouter",
            base_url="https://openrouter.ai/api/v1",
            key_url="https://openrouter.ai/settings/keys",
            default_model="openrouter/auto",
            verify_path="/key",
        ),
    )
}


def usable_models(spec: CloudSpec, ids: list[str]) -> list[str]:
    """Drop embedding, audio and image models from a vendor's list."""
    names = (name.removeprefix("models/") for name in ids)
    return [
        name
        for name in names
        if (not spec.include or re.search(spec.include, name))
        and (not spec.exclude or not re.search(spec.exclude, name))
    ]


class CloudOpenAIProvider(OpenAIProvider):
    """A vendor with an OpenAI-compatible API, on the user's key."""

    def __init__(self, spec: CloudSpec, api_key: str) -> None:
        super().__init__(spec.base_url, api_key, spec.default_model)
        self.spec = spec
        self.name = spec.name
        self.label = spec.label
        self.max_tokens = spec.max_tokens
        self.token_field = spec.token_field
        self.send_temperature = spec.send_temperature

    async def list_models(self) -> list[str]:
        if self.spec.verify_path:
            await self._get(self.spec.verify_path)
        return usable_models(self.spec, await super().list_models())

    def stream(
        self,
        model: str,
        messages: list[dict[str, str]],
        *,
        temperature: float,
        max_tokens: int,
        timeout: float,
    ) -> AsyncIterator[dict[str, Any]]:
        if self.spec.small_models and re.search(self.spec.small_models, model):
            max_tokens = min(max_tokens, self.spec.small_max_tokens)
        return super().stream(
            model, messages, temperature=temperature, max_tokens=max_tokens, timeout=timeout
        )


class AnthropicProvider:
    """Claude through the Messages API."""

    def __init__(self, spec: CloudSpec, api_key: str) -> None:
        self.name = spec.name
        self.label = spec.label
        self.base_url = spec.base_url.rstrip("/")
        self.default_model = spec.default_model
        self.max_tokens: int | None = spec.max_tokens
        self.api_key = api_key

    def _headers(self) -> dict[str, str]:
        return {"x-api-key": self.api_key, "anthropic-version": ANTHROPIC_VERSION}

    async def list_models(self) -> list[str]:
        """Newest first, in the order the API returns them."""
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.get(
                    f"{self.base_url}/models",
                    params={"limit": 1000},
                    headers=self._headers(),
                )
        except httpx.HTTPError as error:
            raise ProviderError(f"{self.label} is not reachable.") from error

        check_status(response, self.api_key)
        try:
            return [str(item["id"]) for item in response.json()["data"]]
        except (ValueError, KeyError, TypeError) as error:
            raise ProviderError(f"{self.label} returned an unexpected response.") from error

    async def stream(
        self,
        model: str,
        messages: list[dict[str, str]],
        *,
        temperature: float,
        max_tokens: int,
        timeout: float,
    ) -> AsyncIterator[dict[str, Any]]:
        # Current Claude models reject a temperature, so it is not sent.
        del temperature
        payload: dict[str, Any] = {
            "model": model,
            "max_tokens": max_tokens,
            "stream": True,
            "system": "\n\n".join(m["content"] for m in messages if m["role"] == "system"),
            "messages": [m for m in messages if m["role"] != "system"],
        }
        headers = self._headers()
        if model.startswith(FALLBACK_MODELS):
            payload["fallbacks"] = "default"
            headers["anthropic-beta"] = FALLBACK_BETA
        limits = httpx.Timeout(timeout, connect=5.0, write=30.0, pool=5.0)

        async with httpx.AsyncClient(timeout=limits) as client:
            try:
                async with client.stream(
                    "POST", f"{self.base_url}/messages", json=payload, headers=headers
                ) as response:
                    if response.status_code >= 400:
                        await response.aread()
                        check_status(response, self.api_key)

                    async for line in response.aiter_lines():
                        if not line.startswith("data:"):
                            continue
                        try:
                            data = json.loads(line[5:])
                        except json.JSONDecodeError:
                            continue

                        kind = data.get("type")
                        delta = data.get("delta") or {}
                        if kind == "content_block_delta" and delta.get("type") == "text_delta":
                            yield {"text": delta.get("text") or ""}
                        elif kind == "message_delta" and delta.get("stop_reason") == "refusal":
                            raise ProviderError("The model declined to answer this request.")
                        elif kind == "message_stop":
                            yield {"done": True}
                            return
                        elif kind == "error":
                            raise ProviderError(f"{self.label} broke off the answer.")
            except httpx.TimeoutException as error:
                raise ProviderError("The provider did not respond in time.") from error
            except httpx.HTTPError as error:
                raise ProviderError(f"Could not connect to the provider: {error}") from error


def cloud_provider(name: str, api_key: str) -> LLMProvider:
    """Provider for one request; `name` must be a key of CLOUD_SPECS."""
    spec = CLOUD_SPECS[name]
    if name == "anthropic":
        return AnthropicProvider(spec, api_key)
    return CloudOpenAIProvider(spec, api_key)
