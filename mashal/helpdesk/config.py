"""Help-desk settings, from MASHAL_HELPDESK_* environment variables. Everything defaults to off.

MASHAL_HELPDESK_ENABLED     1 opens the help desk (guide search works with no AI at all)
MASHAL_HELPDESK_KEEP_TEXT   0 stops the desk keeping question text in its log (counts, topics
                            and outcomes are still kept). Default 1: text is kept, with numbers
                            masked, so the school can see what people need.

AI answers also need the AI layer: MASHAL_AI_ENABLED, a model (MASHAL_AI_PROVIDER; the main
model is Gemma 4 12B) and its release test "community_questions" passed for the help desk's mode
(MASHAL_HELPDESK_MODE, read by mashal.ai.config: "direct", the default, where the model reads
and answers in Pashto, or "translate", the backup, which also needs a translator
(MASHAL_AI_TRANSLATOR) and its "translation" test), or MASHAL_AI_TRIAL=1 while they are run.
"""

from __future__ import annotations

import os
from dataclasses import dataclass


def _flag(env: dict[str, str], name: str, default: bool) -> bool:
    raw = env.get(name)
    if raw is None or not raw.strip():
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class HelpdeskConfig:
    enabled: bool = False
    keep_text: bool = True

    @classmethod
    def from_env(cls, env: dict[str, str] | None = None) -> HelpdeskConfig:
        env = dict(os.environ) if env is None else env
        return cls(
            enabled=_flag(env, "MASHAL_HELPDESK_ENABLED", False),
            keep_text=_flag(env, "MASHAL_HELPDESK_KEEP_TEXT", True),
        )
