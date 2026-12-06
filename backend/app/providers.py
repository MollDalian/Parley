"""LLM providers behind one interface: Ollama and OpenAI-compatible."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any, Protocol

import httpx

from . import llm
from .config import settings


class ProviderError(RuntimeError):
    """Provider unreachable, or an error the user must understand."""


class LLMProvider(Protocol):
    """Everything the API of a model vendor needs."""

    name: str
    label: str
    default_model: str
    # None means: use LLM_MAX_TOKENS.
    max_tokens: int | None

    async def list_models(self) -> list[str]: ...

    def stream(
        self,
        model: str,
        messages: list[dict[str, str]],
        *,
        temperature: float,
        max_tokens: int,
        timeout: float,
    ) -> AsyncIterator[dict[str, Any]]: ...


def model_available(model: str, models: list[str]) -> bool:
    """Also compares without a tag: Ollama calls the default model 'name:latest'."""
    if model in models:
        return True
    base = model.split(":", 1)[0]
    return any(candidate.split(":", 1)[0] == base for candidate in models)


def _error_detail(response: httpx.Response, api_key: str | None) -> str:
    """The vendor's own explanation, without the key and not too long."""
    try:
        data = response.json()
        # Google wraps the error in a list.
        if isinstance(data, list):
            data = data[0]
        error = data.get("error", data)
        message = error if isinstance(error, str) else error.get("message")
    except (ValueError, IndexError, AttributeError):
        return ""
    if not isinstance(message, str) or not message:
        return ""
    if api_key:
        message = message.replace(api_key, "***")
    return message[:300]


def check_status(response: httpx.Response, api_key: str | None) -> None:
    """Turn an error status into a message the user can act on."""
    status = response.status_code
    if status < 400:
        return
    if status == 401:
        raise ProviderError("The provider rejected the API key.")
    if status == 402:
        raise ProviderError("The credit at the provider has run out.")
    if status == 404:
        raise ProviderError("The provider does not know this model or route.")

    detail = _error_detail(response, api_key)
    # 403 and 429 have several causes (region, model access, no credit), so the
    # vendor's explanation is added.
    explanation = f" The provider says: {detail}" if detail else ""
    if status == 403:
        raise ProviderError(f"The provider refused the API key or the request.{explanation}")
    if status == 429:
        raise ProviderError(
            f"The provider is receiving too many requests; try again later.{explanation}"
        )
    raise ProviderError(f"The provider returned status {status}{f': {detail}' if detail else '.'}")


class OllamaProvider:
    name = "ollama"
    label = "Ollama"
    max_tokens: int | None = None

    def __init__(self, base_url: str, default_model: str, num_ctx: int) -> None:
        self.base_url = base_url.rstrip("/")
        self.default_model = default_model
        self.num_ctx = num_ctx

    async def list_models(self) -> list[str]:
        try:
            return await llm.list_models(self.base_url)
        except llm.OllamaError as error:
            raise ProviderError(str(error)) from error

    async def stream(
        self,
        model: str,
        messages: list[dict[str, str]],
        *,
        temperature: float,
        max_tokens: int,
        timeout: float,
    ) -> AsyncIterator[dict[str, Any]]:
        """Normalise Ollama's NDJSON into the standard shape."""
        try:
            async for chunk in llm.stream_chat(
                self.base_url,
                model,
                messages,
                temperature=temperature,
                max_tokens=max_tokens,
                num_ctx=self.num_ctx,
                timeout=timeout,
            ):
                text = (chunk.get("message") or {}).get("content") or ""
                if text:
                    yield {"text": text}
                if chunk.get("done"):
                    yield {
                        "done": True,
                        "eval_count": chunk.get("eval_count"),
                        "prompt_eval_count": chunk.get("prompt_eval_count"),
                        "total_duration_ms": round((chunk.get("total_duration") or 0) / 1_000_000),
                    }
        except llm.OllamaError as error:
            raise ProviderError(str(error)) from error


class OpenAIProvider:
    """Any provider with an OpenAI-compatible API: LM Studio, vLLM, OpenRouter, Groq."""

    name = "openai"
    label = "OpenAI-compatible"
    max_tokens: int | None = None
    token_field = "max_tokens"  # noqa: S105 - JSON field name, not a secret
    send_temperature = True

    def __init__(self, base_url: str, api_key: str | None, default_model: str) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key or None
        self.default_model = default_model

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    async def _get(self, path: str) -> httpx.Response:
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.get(f"{self.base_url}{path}", headers=self._headers())
        except httpx.HTTPError as error:
            raise ProviderError(f"{self.label} is not reachable at {self.base_url}.") from error

        check_status(response, self.api_key)
        return response

    async def list_models(self) -> list[str]:
        response = await self._get("/models")
        try:
            data = response.json().get("data", [])
            return sorted(str(item["id"]) for item in data if item.get("id"))
        except (ValueError, AttributeError, TypeError) as error:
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
        payload: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "stream": True,
            self.token_field: max_tokens,
        }
        if self.send_temperature:
            payload["temperature"] = temperature
        limits = httpx.Timeout(timeout, connect=5.0, write=30.0, pool=5.0)

        async with httpx.AsyncClient(timeout=limits) as client:
            try:
                async with client.stream(
                    "POST",
                    f"{self.base_url}/chat/completions",
                    json=payload,
                    headers=self._headers(),
                ) as response:
                    if response.status_code >= 400:
                        await response.aread()
                        check_status(response, self.api_key)

                    async for line in response.aiter_lines():
                        stripped = line.strip()
                        if not stripped.startswith("data:"):
                            continue
                        content = stripped[5:].strip()
                        if content == "[DONE]":
                            yield {"done": True}
                            return
                        try:
                            data = json.loads(content)
                        except json.JSONDecodeError:
                            continue

                        # Some vendors report a failure halfway inside the stream.
                        if data.get("error"):
                            raise ProviderError("The provider broke off the answer.")

                        choices = data.get("choices") or [{}]
                        choice = choices[0]
                        text = (choice.get("delta") or {}).get("content") or ""
                        if text:
                            yield {"text": text}
                        if choice.get("finish_reason"):
                            yield {"done": True}
                            return
            except httpx.TimeoutException as error:
                raise ProviderError("The provider did not respond in time.") from error
            except httpx.HTTPError as error:
                raise ProviderError(f"Connection to the provider failed: {error}") from error


@dataclass(frozen=True)
class ProviderStatus:
    name: str
    label: str
    reachable: bool
    models: list[str]
    default_model: str
    detail: str | None = None


def build_providers() -> dict[str, LLMProvider]:
    """Ollama always participates; OpenAI-compatible only when configured."""
    providers: dict[str, LLMProvider] = {
        "ollama": OllamaProvider(
            settings.ollama_base_url, settings.ollama_model, settings.ollama_num_ctx
        )
    }
    if settings.openai_base_url:
        providers["openai"] = OpenAIProvider(
            settings.openai_base_url,
            settings.openai_api_key,
            settings.openai_model,
        )
    return providers


async def provider_status() -> list[ProviderStatus]:
    result: list[ProviderStatus] = []
    for provider in build_providers().values():
        try:
            models = await provider.list_models()
        except ProviderError as error:
            result.append(
                ProviderStatus(
                    name=provider.name,
                    label=provider.label,
                    reachable=False,
                    models=[],
                    default_model=provider.default_model,
                    detail=str(error),
                )
            )
            continue

        detail = None
        if not model_available(provider.default_model, models):
            detail = (
                f"Model '{provider.default_model}' is not in the list. "
                f"Pull it or choose another model."
            )
        result.append(
            ProviderStatus(
                name=provider.name,
                label=provider.label,
                reachable=True,
                models=models,
                default_model=provider.default_model,
                detail=detail,
            )
        )
    return result
