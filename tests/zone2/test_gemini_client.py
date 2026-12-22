import pytest
from src.zone2_cloud.gemini.gemini_client import build_prompt

def test_gemini_prompt_builder():
    payload = {
        "farmer_id": "f-123",
        "phone": "555-0000",
        "farmer_name": "John",
        "advisory_tier": "possible",
        "domain": "crop"
    }
    prompt = build_prompt(payload)
    
    # Assert PII stripped
    assert "555-0000" not in prompt
    assert "John" not in prompt
    
    # Assert contract fields present
    assert "f-123" in prompt
    assert "possible" in prompt
    
    # Assert prompt instructions
    assert "STRICT RULES" in prompt


def test_generate_content_falls_back_from_retired_model(monkeypatch):
    """A retired GEMINI_MODEL (HTTP 404) must not break the cloud path: the next model is tried."""
    from src.zone2_cloud.gemini import gemini_client as gc

    monkeypatch.setenv("GEMINI_MODEL", "gemini-2.5-flash-lite")
    monkeypatch.setattr(gc, "_working_model", None)
    tried = []

    class Models:
        def generate_content(self, model, contents, config=None):
            tried.append(model)
            if model == "gemini-2.5-flash-lite":
                raise RuntimeError("404 NOT_FOUND. This model is no longer available to new users.")
            return type("R", (), {"text": "ok"})()

    client = type("C", (), {"models": Models()})()
    assert gc.generate_content(client, "hi").text == "ok"
    assert tried == ["gemini-2.5-flash-lite", "gemini-3.5-flash-lite"]
    # The working model is remembered, so later calls skip the retired one.
    tried.clear()
    gc.generate_content(client, "hi")
    assert tried == ["gemini-3.5-flash-lite"]


def test_generate_content_does_not_hide_other_errors(monkeypatch):
    from src.zone2_cloud.gemini import gemini_client as gc

    class Models:
        def generate_content(self, model, contents, config=None):
            raise RuntimeError("403 PERMISSION_DENIED: API key invalid")

    client = type("C", (), {"models": Models()})()
    with pytest.raises(RuntimeError, match="PERMISSION_DENIED"):
        gc.generate_content(client, "hi")
