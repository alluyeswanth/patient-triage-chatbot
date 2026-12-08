"""Rule-based router with optional OpenAI router in front of it.

route_patient() always returns a valid AnalysisResult:
- LLM disabled or no real key  -> rules
- LLM fails / bad JSON / unknown route -> rules (fallback)
- Safety override: if the rules detect an emergency keyword, the result is
  EMERGENCY even if the LLM said otherwise.
"""
import logging

import llm_router
from config import Settings, get_settings
from schemas import AnalysisResult, ChatRequest
from symptom_analyzer import analyze_symptoms, detect_emergency

logger = logging.getLogger("triage.router")


def route_patient(req: ChatRequest, settings: Settings | None = None) -> AnalysisResult:
    settings = settings or get_settings()
    rules_result = analyze_symptoms(req)

    if not settings.llm_usable:
        return rules_result

    try:
        llm_result = llm_router.analyze_with_llm(req, settings)
    except llm_router.LLMRouterError as exc:
        logger.warning("LLM router failed, using rules: %s", exc)
        return rules_result

    if detect_emergency(req.symptoms) and llm_result.route != "EMERGENCY":
        logger.warning("LLM missed an emergency keyword; rules override applied")
        return rules_result
    return llm_result
