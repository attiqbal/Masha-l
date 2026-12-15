import json

import pytest
from sqlalchemy import select

from mashal.ai import gates
from mashal.ai.breaker import CircuitBreaker
from mashal.ai.config import AIConfig
from mashal.ai.providers import ProviderError, ProviderResult
from mashal.core import content as wf
from mashal.core.models import Teacher

PASSAGE = "زمری بازار ته لاړ. هغه درې مڼې واخیستې. مور یې خوشحاله شوه."

GOOD = {
    "items": [
        {"question": "زمری چېرته لاړ؟", "answer": "بازار ته", "choices": ["بازار ته", "ښوونځي ته"]},
        {"question": "زمری څو مڼې واخیستې؟", "answer": "درې"},
    ]
}


class FakeProvider:
    """Returns what a test tells it to, and counts calls."""

    name, model = "fake", "fake-1"

    def __init__(self, answer=None, fail=False):
        self.answer = GOOD if answer is None else answer
        self.fail = fail
        self.calls = 0

    def complete(self, request):
        self.calls += 1
        if self.fail:
            raise ProviderError("ConnectionRefusedError")
        text = self.answer if isinstance(self.answer, str) else json.dumps(self.answer)
        return ProviderResult(text, self.model, 5)


@pytest.fixture
def fake():
    return FakeProvider


@pytest.fixture
def good():
    return GOOD


@pytest.fixture
def teachers(db, demo):
    t = {x.name: x for x in db.scalars(select(Teacher))}
    return t["Teacher A"], t["Teacher B"], t["Head Teacher"]


@pytest.fixture
def passage(db, teachers):
    a, b, _ = teachers
    v = wf.create_item(
        db, wf.Actor.of(a), kind="passage", title="زمری او مڼې", body=PASSAGE, grade=5
    )
    wf.submit_for_review(db, v, wf.Actor.of(a))
    wf.review(db, v, wf.Actor.of(b), approve=True)
    wf.publish(db, v, wf.Actor.of(b))
    db.commit()
    return v


@pytest.fixture
def ai_on(settings):
    """AI enabled with a stub model whose release test has passed on this hub."""
    cfg = AIConfig(enabled=True, provider="stub", model="stub-1")
    gates.record(settings.data_dir, gates.PRACTICE_DRAFTING, cfg.model_label, 80, 100)
    return cfg


@pytest.fixture
def breaker():
    return CircuitBreaker(threshold=3, cooldown_s=300)
