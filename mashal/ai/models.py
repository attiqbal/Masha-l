"""A log of AI calls, for the release tests and fault finding. It never holds any text, prompt
or answer, and nothing about pupils: only which feature, which model, how long, and whether it
worked. The nightly clean-up deletes rows after 180 days (docs/operations/RETENTION.md)."""

from datetime import UTC, datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from mashal.db import Base


class AICall(Base):
    __tablename__ = "ai_calls"

    id: Mapped[int] = mapped_column(primary_key=True)
    at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), index=True
    )
    feature: Mapped[str] = mapped_column(String(40))
    model: Mapped[str] = mapped_column(String(120))
    ok: Mapped[bool] = mapped_column(Boolean)
    outcome: Mapped[str] = mapped_column(String(40))  # drafted, model_failed, nothing_usable...
    error: Mapped[str] = mapped_column(String(80), default="")  # error type only
    latency_ms: Mapped[int] = mapped_column(Integer, default=0)
    items_kept: Mapped[int] = mapped_column(Integer, default=0)
    items_dropped: Mapped[int] = mapped_column(Integer, default=0)
    requested_by_teacher_id: Mapped[int | None] = mapped_column(ForeignKey("teachers.id"))
    draft_version_id: Mapped[int | None] = mapped_column(ForeignKey("content_versions.id"))
