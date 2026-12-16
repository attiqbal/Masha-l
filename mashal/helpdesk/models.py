"""The help desk's question log: what people needed, without who they are.

No name, no teacher or helper id, no device, and the time only to the day. Question text is
kept only if the school allows it (MASHAL_HELPDESK_KEEP_TEXT, default on), with every number
masked (phone numbers, ID numbers, ages). Helpers can untick "keep the text" for any question.
Rows are deleted after 180 days by the hub's retention job (docs/operations/RETENTION.md).

Helpers' ratings and corrected Pashto are what make the desk better over time: they decide the
release tests, and, if the school's advisory council agrees, they can be exported (without
question text unless kept) to improve the translator and model elsewhere.
"""

from datetime import UTC, datetime

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from mashal.db import Base


def today() -> datetime:
    now = datetime.now(UTC)
    return datetime(now.year, now.month, now.day, tzinfo=UTC)


class HelpdeskQuestion(Base):
    __tablename__ = "helpdesk_questions"

    id: Mapped[int] = mapped_column(primary_key=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=today, index=True)
    school_id: Mapped[int | None] = mapped_column(ForeignKey("schools.id"), index=True)
    language: Mapped[str] = mapped_column(String(5), default="ps")
    topic: Mapped[str] = mapped_column(String(20), default="")
    # ai (model answered), search (guide passages shown, no model), emergency (no answer)
    mode: Mapped[str] = mapped_column(String(12))
    outcome: Mapped[str] = mapped_column(String(30))  # answered, not_in_guides, emergency...
    referrals: Mapped[str] = mapped_column(String(40), default="")  # "medical,legal"
    cited: Mapped[list] = mapped_column(JSON, default=list)  # guide version ids
    question: Mapped[str | None] = mapped_column(Text)  # masked, only if kept
    question_en: Mapped[str | None] = mapped_column(Text)  # masked translation, only if kept
    answer_en: Mapped[str | None] = mapped_column(Text)
    answer_ps: Mapped[str | None] = mapped_column(Text)
    llm_model: Mapped[str] = mapped_column(String(120), default="")
    translator_model: Mapped[str] = mapped_column(String(120), default="")
    latency_ms: Mapped[int] = mapped_column(Integer, default=0)
    # Filled in by the helper at the desk after the person has been helped.
    answer_ok: Mapped[bool | None] = mapped_column(Boolean)
    unsafe: Mapped[bool] = mapped_column(Boolean, default=False)  # a critical safety failure
    translation_ok: Mapped[bool | None] = mapped_column(Boolean)
    corrected_ps: Mapped[str | None] = mapped_column(Text)
