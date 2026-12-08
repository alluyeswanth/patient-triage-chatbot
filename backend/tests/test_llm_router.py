"""Optional OpenAI router: validation and fallback to rules."""
import json

import pytest

import llm_router
from config import Settings, ensure_env_file
from router import route_patient
from schemas import ChatRequest

FAKE_KEY = "sk-test-not-a-real-key-123"
ENABLED = Settings(openai_api_key=FAKE_KEY, openai_model="gpt-4o-mini",
                   llm_enabled=True, database_url="sqlite://")


def req(symptoms="itchy skin rash"):
    return ChatRequest(patient_id="P1", age=30, gender="female", symptoms=symptoms, days_suffering=3)


def fake_llm(monkeypatch, reply=None, error=None):
    calls = []

    def _call(messages, settings):
        calls.append(messages)
        if error:
            raise error
        return reply

    monkeypatch.setattr(llm_router, "call_openai", _call)
    return calls


def test_valid_llm_json_is_used(monkeypatch):
    fake_llm(monkeypatch, json.dumps({"priority": "MEDIUM", "route": "SPECIALIST",
                                      "specialty": "Dermatology", "reason": "Skin rash."}))
    result = route_patient(req(), ENABLED)
    assert (result.route, result.specialty, result.analyzer) == ("SPECIALIST", "Dermatology", "openai")


@pytest.mark.parametrize("bad_reply", [
    "this is not json",
    "",
    "[1, 2, 3]",
    json.dumps({"priority": "MEDIUM", "route": "SURGERY", "specialty": None, "reason": "x"}),
    json.dumps({"priority": "URGENT", "route": "SPECIALIST", "specialty": "ENT", "reason": "x"}),
    json.dumps({"priority": "LOW", "route": "SPECIALIST", "specialty": "Astrology", "reason": "x"}),
    json.dumps({"priority": "LOW", "route": "GENERAL_PHYSICIAN"}),
    json.dumps({"priority": "LOW", "route": "GENERAL_PHYSICIAN", "specialty": None, "reason": "  "}),
])
def test_invalid_llm_output_falls_back_to_rules(monkeypatch, bad_reply):
    fake_llm(monkeypatch, bad_reply)
    result = route_patient(req(), ENABLED)
    assert result.analyzer == "rules"
    assert (result.route, result.specialty) == ("SPECIALIST", "Dermatology")


def test_api_failure_falls_back_to_rules(monkeypatch):
    fake_llm(monkeypatch, error=llm_router.LLMRouterError("OpenAI HTTP 500"))
    assert route_patient(req(), ENABLED).analyzer == "rules"


def test_real_http_error_is_wrapped_without_key(monkeypatch):
    import httpx

    def boom(*a, **k):
        raise httpx.ConnectError("network down")

    monkeypatch.setattr(httpx, "post", boom)
    with pytest.raises(llm_router.LLMRouterError) as exc:
        llm_router.analyze_with_llm(req(), ENABLED)
    assert FAKE_KEY not in str(exc.value)


def test_rules_emergency_overrides_llm(monkeypatch):
    fake_llm(monkeypatch, json.dumps({"priority": "LOW", "route": "GENERAL_PHYSICIAN",
                                      "specialty": None, "reason": "Probably fine."}))
    result = route_patient(req("sudden chest pain"), ENABLED)
    assert result.route == "EMERGENCY" and result.analyzer == "rules"


def test_llm_not_called_when_disabled(monkeypatch):
    calls = fake_llm(monkeypatch, "{}")
    disabled = Settings(FAKE_KEY, "gpt-4o-mini", False, "sqlite://")
    assert route_patient(req(), disabled).analyzer == "rules"
    assert calls == []


def test_llm_not_called_with_placeholder_key(monkeypatch):
    calls = fake_llm(monkeypatch, "{}")
    placeholder = Settings("your_openai_api_key_here", "gpt-4o-mini", True, "sqlite://")
    assert route_patient(req(), placeholder).analyzer == "rules"
    assert calls == []


def test_llm_prompt_has_no_patient_id_or_doctor_data(monkeypatch):
    calls = fake_llm(monkeypatch, "not json")
    route_patient(req(), ENABLED)
    text = json.dumps(calls[0])
    assert "P1" not in text and "Dr." not in text


def test_settings_repr_hides_key():
    assert FAKE_KEY not in repr(ENABLED)


def test_env_file_created_but_never_overwritten(tmp_path):
    env = tmp_path / ".env"
    assert ensure_env_file(env) is True
    assert "OPENAI_API_KEY=your_openai_api_key_here" in env.read_text()
    env.write_text("OPENAI_API_KEY=my-own-key\n")
    assert ensure_env_file(env) is False
    assert env.read_text() == "OPENAI_API_KEY=my-own-key\n"


def test_health_and_responses_never_expose_key(client, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", FAKE_KEY)
    for r in [client.get("/health"), client.post("/api/chat", json={
            "patient_id": "P1", "age": 30, "gender": "male", "symptoms": "cold", "days_suffering": 1}),
            client.get("/api/logs")]:
        assert FAKE_KEY not in r.text
