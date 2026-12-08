"""Optional OpenAI symptom analysis.

The LLM only *classifies* symptoms. It never sees doctor data and cannot book
anything. Its reply must be JSON with: priority, route, specialty, reason.
Anything invalid raises LLMRouterError so the caller falls back to rules.
"""
import json
from typing import Any

import httpx
from pydantic import BaseModel, ValidationError, field_validator, model_validator

from config import Settings
from condition_mapping import SPECIALIST_TITLES
from schemas import SPECIALTIES, AnalysisResult, ChatRequest, Priority, Route

OPENAI_URL = "https://api.openai.com/v1/chat/completions"
TIMEOUT_SECONDS = 15.0

SYSTEM_PROMPT = f"""You are a triage classifier for a clinic chatbot. You do NOT diagnose.
Classify the patient's symptoms and reply with ONLY a JSON object:
{{"priority": "HIGH"|"MEDIUM"|"LOW",
  "route": "EMERGENCY"|"GENERAL_PHYSICIAN"|"SPECIALIST",
  "specialty": one of {list(SPECIALTIES)} or null,
  "reason": short plain-English explanation}}
Rules: life-threatening symptoms -> EMERGENCY/HIGH, specialty null.
Symptoms needing a specific department -> SPECIALIST with a specialty from the list.
Recognized serious or chronic diseases in the symptoms OR existing conditions
(e.g. cancer -> Oncology, HIV -> Infectious Disease, diabetes -> Endocrinology) -> SPECIALIST.
Mild, common or unclear symptoms -> GENERAL_PHYSICIAN, specialty null.
Use existing conditions as context; do not assume a symptom confirms a disease."""


class LLMRouterError(Exception):
    """Any failure: network, HTTP error, bad JSON, or invalid fields."""


class LLMDecision(BaseModel):
    priority: Priority
    route: Route
    specialty: str | None = None
    reason: str

    @field_validator("reason")
    @classmethod
    def reason_not_empty(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("reason must not be empty")
        return v[:500]

    @model_validator(mode="after")
    def check_specialty(self):
        if self.route == "SPECIALIST":
            if self.specialty not in SPECIALTIES:
                raise ValueError(f"unknown specialty: {self.specialty!r}")
        else:
            self.specialty = None  # only specialists have a specialty
        return self


def build_messages(req: ChatRequest) -> list[dict[str, str]]:
    # Only clinical fields are sent: no patient ID.
    user = (
        f"Age: {req.age}\nGender: {req.gender}\nSymptoms: {req.symptoms}\n"
        f"Days suffering: {req.days_suffering}\nExisting conditions: {req.existing_conditions or 'none'}"
    )
    return [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": user}]


def call_openai(messages: list[dict[str, str]], settings: Settings) -> str:
    """Call the Chat Completions API and return the raw message text."""
    try:
        resp = httpx.post(
            OPENAI_URL,
            headers={"Authorization": f"Bearer {settings.openai_api_key}"},
            json={
                "model": settings.openai_model,
                "messages": messages,
                "temperature": 0,
                "response_format": {"type": "json_object"},
            },
            timeout=TIMEOUT_SECONDS,
        )
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"]
    except httpx.HTTPStatusError as exc:
        # Status code only: never include headers (they hold the key).
        raise LLMRouterError(f"OpenAI HTTP {exc.response.status_code}") from None
    except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError) as exc:
        raise LLMRouterError(f"OpenAI request failed: {type(exc).__name__}") from None


def parse_decision(raw: str) -> AnalysisResult:
    try:
        data: Any = json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        raise LLMRouterError("LLM returned invalid JSON") from None
    if not isinstance(data, dict):
        raise LLMRouterError("LLM JSON is not an object")
    try:
        decision = LLMDecision.model_validate(data)
    except ValidationError as exc:
        raise LLMRouterError(f"LLM JSON failed validation: {exc.error_count()} error(s)") from None
    title = SPECIALIST_TITLES.get(decision.specialty) if decision.specialty else None
    if decision.route == "GENERAL_PHYSICIAN":
        title = "General Physician"
    return AnalysisResult(**decision.model_dump(), specialist_title=title, analyzer="openai")


def analyze_with_llm(req: ChatRequest, settings: Settings) -> AnalysisResult:
    return parse_decision(call_openai(build_messages(req), settings))
