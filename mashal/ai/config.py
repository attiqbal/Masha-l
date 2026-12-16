"""AI settings, from MASHAL_AI_* environment variables. Everything defaults to off.

MASHAL_AI_ENABLED    1 to allow AI at all (also read by mashal.config.Settings)
MASHAL_AI_PROVIDER   none (default) | stub | llamacpp | ollama
MASHAL_AI_URL        the local model server (default http://127.0.0.1:8080 for llama.cpp
                     and llamafile, http://127.0.0.1:11434 for Ollama). Must be this computer.
MASHAL_AI_MODEL      the model name the server should use, recorded with every draft
MASHAL_AI_TIMEOUT    seconds to wait for a draft (default 60)
MASHAL_AI_TRIAL      1 lets teachers try a feature before its release test has passed,
                     to produce the drafts that the test rates (drafts only, as always)
MASHAL_AI_TRANSLATOR none (default) | stub | ctranslate2 | llm: the Pashto <-> English
                     translator used by the community help desk (mashal/ai/translation.py)
MASHAL_AI_TRANSLATOR_MODEL  for ctranslate2, the folder on this hub that holds the converted
                     model (for example MADLAD-400-3B-MT, int8); for llm, leave empty
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

PROVIDERS = ("none", "stub", "llamacpp", "ollama")
TRANSLATORS = ("none", "stub", "ctranslate2", "llm")
DEFAULT_URLS = {"llamacpp": "http://127.0.0.1:8080", "ollama": "http://127.0.0.1:11434"}
LOOPBACK = {"127.0.0.1", "localhost", "::1"}


class AIConfigError(ValueError):
    pass


def _flag(env: dict[str, str], name: str) -> bool:
    return env.get(name, "").strip().lower() in {"1", "true", "yes", "on"}


def require_loopback(url: str) -> str:
    """No pupil text or teacher text may leave the hub: only a server on this computer."""
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or parsed.hostname not in LOOPBACK:
        raise AIConfigError(
            f"MASHAL_AI_URL must point at this computer (127.0.0.1), not {parsed.hostname!r}"
        )
    return url.rstrip("/")


@dataclass(frozen=True)
class AIConfig:
    enabled: bool = False
    provider: str = "none"
    url: str = ""
    model: str = ""
    timeout_s: float = 60.0
    trial: bool = False
    translator: str = "none"
    translator_model: str = ""

    @classmethod
    def from_env(cls, env: dict[str, str] | None = None) -> AIConfig:
        env = dict(os.environ) if env is None else env
        provider = (env.get("MASHAL_AI_PROVIDER") or "none").strip().lower()
        if provider in ("", "off", "builtin"):
            provider = "none"
        if provider not in PROVIDERS:
            raise AIConfigError(f"unknown MASHAL_AI_PROVIDER {provider!r}")
        url = env.get("MASHAL_AI_URL") or DEFAULT_URLS.get(provider, "")
        if url:
            url = require_loopback(url)
        try:
            timeout = float(env.get("MASHAL_AI_TIMEOUT") or 60)
        except ValueError as exc:
            raise AIConfigError("MASHAL_AI_TIMEOUT must be a number of seconds") from exc
        translator = (env.get("MASHAL_AI_TRANSLATOR") or "none").strip().lower()
        if translator in ("", "off"):
            translator = "none"
        if translator not in TRANSLATORS:
            raise AIConfigError(f"unknown MASHAL_AI_TRANSLATOR {translator!r}")
        return cls(
            enabled=_flag(env, "MASHAL_AI_ENABLED"),
            provider=provider,
            url=url,
            model=(env.get("MASHAL_AI_MODEL") or "").strip(),
            timeout_s=timeout,
            trial=_flag(env, "MASHAL_AI_TRIAL"),
            translator=translator,
            translator_model=(env.get("MASHAL_AI_TRANSLATOR_MODEL") or "").strip(),
        )

    @property
    def model_label(self) -> str:
        return f"{self.provider}:{self.model or 'default'}"

    @property
    def translator_label(self) -> str:
        """Names the exact translator, so a release test passed by one never counts for
        another. An "llm" translator is the main model, so its label includes that model."""
        if self.translator == "llm":
            return f"llm:{self.model_label}"
        name = Path(self.translator_model).name if self.translator_model else "default"
        return f"{self.translator}:{name}"
