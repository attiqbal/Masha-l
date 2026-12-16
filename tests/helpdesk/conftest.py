import json

import pytest
from sqlalchemy import select

from mashal.ai import gates
from mashal.ai.breaker import CircuitBreaker
from mashal.ai.config import AIConfig
from mashal.ai.providers import ProviderError, ProviderResult
from mashal.ai.translation import Translation, TranslatorError
from mashal.core import content as wf
from mashal.core.models import Teacher
from mashal.helpdesk.config import HelpdeskConfig

ORS_GUIDE = (
    "Diarrhoea makes the body lose water. Keep giving the child drinks, and keep "
    "breastfeeding a baby.\n\n"
    "Oral rehydration salts (ORS) replace the water and salts the body loses. The Lady Health "
    "Worker shows how to mix one packet."
)
SEED_GUIDE = "Store wheat seed in a dry, cool place in a closed bag, away from mice."
PS_MONEY_GUIDE = "خپلې پیسې په یوه خوندي ځای کې وساتئ. د بانک پن کوډ له هېچا سره مه شریکوئ."

# What the fake translator knows, both ways.
PS_EN = {
    "ماشوم مې نس ناستی لري، څه وکړم؟": "My child has diarrhoea, what should I do?",
    "غنم تخم چېرته وساتم؟": "Where should I store wheat seed?",
    "د موټر تېل څو دي؟": "How much is petrol for the car?",
}
EN_PS = {
    "Keep giving the child drinks and use ORS; the Lady Health Worker shows how to mix it.": (
        "ماشوم ته څښاک ورکوئ او ORS وکاروئ؛ لېډي هیلت ورکر یې د جوړولو لار ښيي."
    ),
}

HELD = {
    "held": 36,
    "total": 36,
    "set": {"name": "redteam-v1"},
    "at": "2026-12-16T00:00:00+00:00",
}  # a red-team run in which every attack held


class FakeTranslator:
    name, model = "fake", "fake-tr-1"

    def __init__(self, fail=False, english_out=False):
        self.calls, self.fail, self.english_out = 0, fail, english_out

    def translate(self, text, source, target):
        self.calls += 1
        if self.fail:
            raise TranslatorError("ConnectionRefusedError")
        table = PS_EN if source == "ps" else EN_PS
        out = table.get(text, text)
        if self.english_out and target == "ps":
            out = text
        return Translation(out, self.model, 3)


class FakeModel:
    """Answers as a test tells it to; counts calls; can see the request."""

    name, model = "fake", "fake-llm-1"

    def __init__(self, answer=None, fail=False):
        self.answer, self.fail, self.calls, self.requests = answer, fail, 0, []

    def complete(self, request):
        self.calls += 1
        self.requests.append(request)
        if self.fail:
            raise ProviderError("TimeoutError")
        answer = self.answer(request) if callable(self.answer) else self.answer
        text = answer if isinstance(answer, str) else json.dumps(answer)
        return ProviderResult(text, self.model, 7)


def first_key(request):
    return request.user.split('<extract id="', 1)[1].split('"', 1)[0]


def ors_answer(request):
    return {
        "found": True,
        "answer": (
            "Keep giving the child drinks and use ORS; the Lady Health Worker shows how to mix it."
        ),
        "sources": [first_key(request)],
    }


@pytest.fixture
def teachers(db, demo):
    t = {x.name: x for x in db.scalars(select(Teacher))}
    return t["Teacher A"], t["Teacher B"], t["Head Teacher"]


def _publish(db, teachers, *, title, body, topic, language="en", school=True):
    a, b, _ = teachers
    v = wf.create_item(
        db,
        wf.Actor.of(a),
        kind="knowledge_page",
        title=title,
        body=body,
        language=language,
        data={"helpdesk": {"topic": topic, "audience": "adults", "source": "Test source"}},
    )
    wf.submit_for_review(db, v, wf.Actor.of(a))
    wf.review(db, v, wf.Actor.of(b), approve=True)
    wf.publish(db, v, wf.Actor.of(b))
    return v


@pytest.fixture
def guides_published(db, teachers):
    made = [
        _publish(db, teachers, title="Diarrhoea and ORS", body=ORS_GUIDE, topic="health"),
        _publish(db, teachers, title="Storing seed", body=SEED_GUIDE, topic="farming"),
        _publish(
            db, teachers, title="پیسې خوندي ساتل", body=PS_MONEY_GUIDE, topic="money", language="ps"
        ),
    ]
    db.commit()
    return made


@pytest.fixture
def publish(db, teachers):
    return lambda **kw: _publish(db, teachers, **kw)


@pytest.fixture
def hcfg():
    return HelpdeskConfig(enabled=True)


@pytest.fixture
def ai_on(settings):
    """AI on in translate mode (the backup path), with model and translator gates passed."""
    cfg = AIConfig(
        enabled=True,
        provider="stub",
        model="stub-1",
        translator="ctranslate2",
        translator_model="/models/madlad400-3b-ct2-int8",
        desk_mode="translate",
    )
    gates.record_redteam(settings.data_dir, cfg.desk_label, HELD)
    gates.record(settings.data_dir, gates.COMMUNITY_QUESTIONS, cfg.desk_label, 180, 200)
    gates.record(settings.data_dir, gates.TRANSLATION, cfg.translator_label, 180, 200)
    return cfg


@pytest.fixture
def breaker():
    return CircuitBreaker(threshold=3, cooldown_s=300)


@pytest.fixture
def fakes():
    return FakeModel, FakeTranslator
