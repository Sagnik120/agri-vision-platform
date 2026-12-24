"""Gemini text client: one shared client (no 'client has been closed'), and a search-quota 429 pauses web search
without tripping the shared circuit breaker. No network: the client is faked."""

import pytest

from src.zone2_cloud.gemini import text_llm
from src.zone2_cloud.resilience import CLOUD_BREAKER


@pytest.fixture(autouse=True)
def _env(tmp_path, monkeypatch):
    monkeypatch.setenv("GEMINI_ENABLED", "true")
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setenv("GEMINI_BUDGET_FILE", str(tmp_path / "b.json"))
    text_llm._SEARCH.update(blocked_until=0.0, reason=None)
    CLOUD_BREAKER.reset()
    yield
    text_llm._SEARCH.update(blocked_until=0.0, reason=None)
    CLOUD_BREAKER.reset()


class _Resp:
    text = "OK"
    candidates = []


class _Models:
    def __init__(self, fail_search):
        self.calls, self.fail_search = 0, fail_search

    def generate_content(self, model, contents, config):
        self.calls += 1
        if getattr(config, "tools", None) and self.fail_search:
            raise RuntimeError("429 RESOURCE_EXHAUSTED. You exceeded your current quota")
        return _Resp()


def test_client_is_shared_per_key(monkeypatch):
    made = []

    class FakeClient:
        def __init__(self, **kw):
            made.append(kw)

    import google.genai as genai
    monkeypatch.setattr(genai, "Client", FakeClient)
    text_llm._CLIENT.clear()
    assert text_llm._client() is text_llm._client() and len(made) == 1
    monkeypatch.setenv("GEMINI_API_KEY", "other-key")
    text_llm._client()
    assert len(made) == 2
    text_llm._CLIENT.clear()


def test_search_quota_pauses_search_but_not_text(monkeypatch):
    monkeypatch.setenv("GEMINI_SEARCH_RPD", "40")  # independent of the local .env (search may be off there)
    models = _Models(fail_search=True)
    monkeypatch.setattr(text_llm, "_client", lambda: type("C", (), {"models": models})())
    for _ in range(4):
        assert text_llm.grounded_search("msp of wheat?") is None
    assert models.calls == 1, "after the first 429, search is paused instead of retried"
    assert text_llm.search_status()["available"] is False and "429" in text_llm.search_status()["reason"]
    assert text_llm.generate_text("hello") == "OK"  # text generation unaffected, breaker still closed


def test_text_quota_pauses_text_calls(monkeypatch):
    from src.zone2_cloud.gemini import text_llm
    monkeypatch.setattr(text_llm, "gemini_ready", lambda: True)
    monkeypatch.setattr(text_llm.BUDGET, "take", lambda kind="text": True)
    monkeypatch.setitem(text_llm._TEXT_PAUSE, "until", 0.0)
    calls = []

    class Models:
        def generate_content(self, **kw):
            calls.append(1)
            raise RuntimeError("429 RESOURCE_EXHAUSTED quota")

    class C:
        models = Models()

    monkeypatch.setattr(text_llm, "_client", lambda: C())
    assert text_llm.generate_text("hi") is None
    assert text_llm.generate_text("hi again") is None  # paused: not sent
    assert len(calls) == 1
    assert text_llm.text_paused_for() > 0
    text_llm._TEXT_PAUSE["until"] = 0.0


def test_retry_skips_quota_errors():
    from src.zone2_cloud.resilience import retry_with_backoff
    n = []

    def boom():
        n.append(1)
        raise RuntimeError("429 RESOURCE_EXHAUSTED")
    import pytest
    with pytest.raises(RuntimeError):
        retry_with_backoff(boom, attempts=3, sleep=lambda s: None, retry_quota=False)
    assert len(n) == 1
