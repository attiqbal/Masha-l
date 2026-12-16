"""Starter tables: teachers' recordings of the cards (the audio slots)."""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from mashal.db import Base


class StarterClip(Base):
    """A teacher saying one card aloud: a letter and its sound, a number, a colour.

    Keyed by deck type and card key, not by content version, so a recording survives an edit
    that does not change what the card says. It is tied to that text (a hash): if the card's
    wording changes, the clip is no longer played until a teacher records it again.
    """

    __tablename__ = "starter_clip"

    deck: Mapped[str] = mapped_column(String(32), primary_key=True)
    card_key: Mapped[str] = mapped_column(String(64), primary_key=True)
    file: Mapped[str] = mapped_column(String(120))
    mime: Mapped[str] = mapped_column(String(40))
    text_hash: Mapped[str] = mapped_column(String(64))
    teacher_id: Mapped[int] = mapped_column(ForeignKey("teachers.id"))
    recorded_at: Mapped[datetime] = mapped_column(DateTime)
