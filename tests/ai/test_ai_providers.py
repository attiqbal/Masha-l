import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from mashal.ai.breaker import CircuitBreaker
from mashal.ai.config import AIConfig
from mashal.ai.drafting import SCHEMA, check_items
from mashal.ai.providers import (
    LlamaCppProvider,
    OllamaProvider,
    ProviderError,
    ProviderRequest,
    StubProvider,
    build_provider,
)

ANSWER = json.dumps({"items": [{"question": "څوک؟", "answer": "زمری"}]}, ensure_ascii=False)


@pytest.fixture
def server():
    """A pretend model server on 127.0.0.1 that records what it was sent."""
    seen = {}

    class H(BaseHTTPRequestHandler):
        def do_POST(self):  # noqa: N802
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            seen["path"], seen["body"] = self.path, body
            if self.path == "/v1/chat/completions":
                out = {
                    "model": "pashto-model.gguf",
                    "choices": [{"message": {"content": ANSWER}, "finish_reason": "stop"}],
                }
            elif self.path == "/api/chat":
                out = {"message": {"content": ANSWER}, "done_reason": "stop"}
            else:
                self.send_error(404)
                return
            data = json.dumps(out).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *a):
            pass

    httpd = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_port}", seen
    httpd.shutdown()


REQ = ProviderRequest(system="sys", user="<passage>متن</passage>", schema=SCHEMA)


def test_llamacpp_wire_format(server, monkeypatch):
    url, seen = server
    monkeypatch.setenv("HTTP_PROXY", "http://proxy.invalid:9")  # must be ignored
    r = LlamaCppProvider(url, "", 5).complete(REQ)
    assert json.loads(r.text)["items"][0]["answer"] == "زمری"
    assert r.model == "pashto-model.gguf"
    assert seen["path"] == "/v1/chat/completions"
    assert seen["body"]["response_format"]["schema"] == SCHEMA
    assert seen["body"]["messages"][0] == {"role": "system", "content": "sys"}


def test_ollama_wire_format(server):
    url, seen = server
    r = OllamaProvider(url, "pashto:7b", 5).complete(REQ)
    assert json.loads(r.text)["items"]
    assert seen["path"] == "/api/chat" and seen["body"]["format"] == SCHEMA
    assert seen["body"]["stream"] is False and seen["body"]["model"] == "pashto:7b"


def test_no_server_is_a_provider_error():
    with pytest.raises(ProviderError):
        LlamaCppProvider("http://127.0.0.1:9", "", 1).complete(REQ)


def test_build_provider():
    assert build_provider(AIConfig()) is None
    assert isinstance(build_provider(AIConfig(provider="stub")), StubProvider)
    cfg = AIConfig.from_env({"MASHAL_AI_PROVIDER": "llamacpp"})
    assert cfg.url == "http://127.0.0.1:8080"
    assert isinstance(build_provider(cfg), LlamaCppProvider)


def test_stub_answers_in_shape():
    text = StubProvider().complete(REQ).text
    kept, problems = check_items(text, 5)
    assert kept and not problems


def test_breaker_reopens_after_cooldown():
    t = [0.0]
    b = CircuitBreaker(threshold=2, cooldown_s=10, clock=lambda: t[0])
    b.record_failure()
    assert not b.is_open()
    b.record_failure()
    assert b.is_open()
    t[0] = 11
    assert not b.is_open()
    b.record_failure()
    b.record_success()
    b.record_failure()
    assert not b.is_open()  # a success resets the count


@pytest.mark.parametrize(
    "item, ok",
    [
        ({"question": "څو مڼې؟", "answer": "۳"}, True),
        ({"question": "څو مڼې؟", "answer": "3"}, True),
        ({"question": "څو مڼې؟", "answer": "درې", "choices": ["یوه", "دوه"]}, False),
        ({"question": "څو مڼې؟", "answer": "درې", "choices": ["درې", "درې"]}, False),
        ({"question": "څو مڼې؟", "answer": "درې", "choices": "درې"}, False),
        ({"question": "How many?", "answer": "three"}, False),
        ({"question": "څو‮ مڼې؟", "answer": "درې"}, True),
        ({"question": "" + "ا" * 401, "answer": "درې"}, False),
    ],
)
def test_check_items(item, ok):
    kept, _ = check_items(json.dumps({"items": [item]}), 5)
    assert bool(kept) is ok
    if kept:
        assert "‮" not in kept[0]["question"]


def test_check_items_respects_the_count_and_drops_repeats():
    items = [{"question": "پوښتنه؟", "answer": "هو"}] * 3 + [
        {"question": f"پوښتنه {n}؟", "answer": "هو"} for n in range(10)
    ]
    kept, problems = check_items(json.dumps({"items": items}), 4)
    assert len(kept) == 4 and any("repeated" in p for p in problems)
