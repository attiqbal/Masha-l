"""Model runners behind one small interface. Standard library only (urllib), and only ever to a
server on this computer:

- ``llamacpp``: llama.cpp's ``llama-server`` or Mozilla's llamafile (OpenAI-style
  /v1/chat/completions, with a JSON schema so the model can only answer in the agreed shape)
- ``ollama``: Ollama's /api/chat, with the same JSON schema as its ``format``
- ``stub``: no model; a fixed, deterministic answer for development and tests

``build_provider`` returns None when no AI is configured, and the caller falls back to
teachers writing by hand.
"""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Protocol

from mashal.ai.config import AIConfig, require_loopback


@dataclass(frozen=True)
class ProviderRequest:
    system: str
    user: str
    schema: dict[str, Any]
    max_output_tokens: int = 1200
    temperature: float = 0.2


@dataclass(frozen=True)
class ProviderResult:
    text: str  # JSON text that should match the request's schema
    model: str
    latency_ms: int


class ProviderError(RuntimeError):
    """The model did not give a usable answer. Only the error type is ever logged."""


class Provider(Protocol):
    name: str
    model: str

    def complete(self, request: ProviderRequest) -> ProviderResult: ...


# Never send hub traffic through a proxy, even if one is set in the environment.
_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def _post_json(url: str, body: dict[str, Any], timeout_s: float) -> dict[str, Any]:
    require_loopback(url)
    req = urllib.request.Request(  # noqa: S310 - http(s) to loopback only, checked above
        url,
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with _OPENER.open(req, timeout=timeout_s) as r:  # noqa: S310 - loopback only, checked
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as exc:
        raise ProviderError(f"HTTP {exc.code}") from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise ProviderError(type(exc).__name__) from exc
    except ValueError as exc:
        raise ProviderError("not JSON") from exc


class LlamaCppProvider:
    """llama.cpp's llama-server or a llamafile, started with the model on this hub."""

    name = "llamacpp"

    def __init__(self, url: str, model: str, timeout_s: float) -> None:
        self.url, self.model, self.timeout_s = require_loopback(url), model, timeout_s

    def complete(self, request: ProviderRequest) -> ProviderResult:
        t0 = time.monotonic()
        body: dict[str, Any] = {
            "messages": [
                {"role": "system", "content": request.system},
                {"role": "user", "content": request.user},
            ],
            "temperature": request.temperature,
            "max_tokens": request.max_output_tokens,
            "response_format": {"type": "json_object", "schema": request.schema},
            "stream": False,
        }
        if self.model:
            body["model"] = self.model
        out = _post_json(f"{self.url}/v1/chat/completions", body, self.timeout_s)
        try:
            choice = out["choices"][0]
            text = choice["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise ProviderError("unexpected answer shape") from exc
        if choice.get("finish_reason") not in (None, "stop"):
            raise ProviderError(f"finish_reason={choice.get('finish_reason')}")
        model = out.get("model") or self.model or "llamacpp"
        return ProviderResult(text, str(model), int((time.monotonic() - t0) * 1000))


class OllamaProvider:
    name = "ollama"

    def __init__(self, url: str, model: str, timeout_s: float) -> None:
        if not model:
            raise ProviderError("Ollama needs MASHAL_AI_MODEL")
        self.url, self.model, self.timeout_s = require_loopback(url), model, timeout_s

    def complete(self, request: ProviderRequest) -> ProviderResult:
        t0 = time.monotonic()
        out = _post_json(
            f"{self.url}/api/chat",
            {
                "model": self.model,
                "messages": [
                    {"role": "system", "content": request.system},
                    {"role": "user", "content": request.user},
                ],
                "stream": False,
                "format": request.schema,
                "options": {
                    "temperature": request.temperature,
                    "num_predict": request.max_output_tokens,
                },
            },
            self.timeout_s,
        )
        try:
            text = out["message"]["content"]
        except (KeyError, TypeError) as exc:
            raise ProviderError("unexpected answer shape") from exc
        if out.get("done_reason") not in (None, "stop"):
            raise ProviderError(f"done_reason={out.get('done_reason')}")
        return ProviderResult(text, self.model, int((time.monotonic() - t0) * 1000))


class StubProvider:
    """No model. Turns the first sentences of the passage into simple recall questions, so the
    whole flow can be tried and tested without a model."""

    name = "stub"
    model = "stub-1"

    def complete(self, request: ProviderRequest) -> ProviderResult:
        passage = request.user.split("<passage>", 1)[-1].split("</passage>", 1)[0]
        sentences = [s.strip() for s in passage.replace("؟", ".").split(".") if s.strip()]
        items = [
            {"question": f"په متن کې دا جمله شته: «{s}»؟", "answer": "هو", "choices": ["هو", "نه"]}
            for s in sentences[:3]
        ]
        return ProviderResult(json.dumps({"items": items}, ensure_ascii=False), self.model, 0)


def build_provider(cfg: AIConfig) -> Provider | None:
    if cfg.provider == "none":
        return None
    if cfg.provider == "stub":
        return StubProvider()
    if cfg.provider == "llamacpp":
        return LlamaCppProvider(cfg.url, cfg.model, cfg.timeout_s)
    if cfg.provider == "ollama":
        return OllamaProvider(cfg.url, cfg.model, cfg.timeout_s)
    return None
