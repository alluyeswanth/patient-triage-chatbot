"""Rule-based symptom analyzer.

Reads ALL patient inputs: symptoms, existing conditions, age and days suffering.

Order of checks:
1. EMERGENCY   - life-threatening warning signs in the symptoms (always wins).
2. SPECIALIST  - child under 14 -> Pediatrics; otherwise the best-scoring
                 department from condition_mapping (diseases and
                 department-specific symptoms, in symptoms OR existing conditions).
3. GENERAL_PHYSICIAN - mild, common or unclear symptoms with no specialist signs.

Existing conditions are used as medical context. A symptom alone never
"confirms" a disease: we only say a condition was *mentioned*.
This is keyword triage guidance, NOT diagnosis.
"""
import re
from collections import defaultdict

from condition_mapping import (CONDITION_RULES, SPECIALIST_TITLES, TIE_BREAK_ORDER, WEIGHTS,
                               ConditionRule, with_article)
from schemas import AnalysisResult, ChatRequest

EMERGENCY_KEYWORDS = [
    # severe chest pain / heart attack
    "chest pain", "chest pressure", "chest tightness", "heart attack",
    # severe breathing difficulty
    "difficulty breathing", "severe breathing difficulty", "shortness of breath",
    "can't breathe", "cannot breathe", "not breathing", "choking",
    # unconsciousness
    "unconscious", "unresponsive", "fainted", "passed out", "loss of consciousness",
    # seizures (prolonged, repeated or new)
    "seizure", "seizures", "convulsion", "convulsions",
    # stroke warning signs
    "stroke", "face drooping", "slurred speech", "sudden weakness", "paralysis",
    # heavy bleeding
    "severe bleeding", "heavy bleeding", "coughing blood", "coughing up blood", "vomiting blood",
    # other life-threatening
    "suicidal", "suicide", "overdose", "poisoning", "anaphylaxis", "throat swelling",
    "severe burn", "head injury", "worst headache",
]

PEDIATRIC_AGE_LIMIT = 14          # patients younger than this go to Pediatrics
LONG_DURATION_DAYS = 14           # mild symptoms lasting this long -> MEDIUM priority
NEGATIONS = {"no", "not", "without", "denies", "never"}

# (keyword, rule) pairs, longest keyword first so "skin cancer" beats "skin" and "cancer".
_KEYWORD_INDEX: list[tuple[str, ConditionRule]] = sorted(
    ((kw, rule) for rule in CONDITION_RULES for kw in rule.keywords),
    key=lambda pair: len(pair[0]), reverse=True,
)


def _normalize(text: str) -> str:
    text = (text or "").lower().replace("’", "'")
    return re.sub(r"\s+", " ", text).strip()


def _is_negated(text: str, start: int) -> bool:
    """True if one of the three words before the match is a negation ("no history of cancer")."""
    return bool(NEGATIONS.intersection(text[:start].split()[-3:]))


def _find_keywords(text: str, keywords: list[str]) -> list[str]:
    """Whole-word, non-negated keyword matches."""
    found = []
    for kw in keywords:
        for m in re.finditer(rf"\b{re.escape(kw)}\b", text):
            if not _is_negated(text, m.start()):
                found.append(kw)
                break
    return found


def find_conditions(text: str) -> list[tuple[ConditionRule, str]]:
    """Match condition rules in text. A longer phrase hides shorter ones inside it."""
    text = _normalize(text)
    taken = [False] * len(text)
    matches: list[tuple[ConditionRule, str]] = []
    for kw, rule in _KEYWORD_INDEX:
        for m in re.finditer(rf"\b{re.escape(kw)}\b", text):
            if any(taken[m.start():m.end()]):
                continue
            for i in range(m.start(), m.end()):
                taken[i] = True
            if not _is_negated(text, m.start()) and (rule, kw) not in matches:
                matches.append((rule, kw))
    return matches


def _describe(matches_by_source: dict[str, list[tuple[ConditionRule, str]]]) -> list[str]:
    labels = {"symptoms": "mentioned in symptoms", "conditions": "existing condition"}
    out = []
    for source, matches in matches_by_source.items():
        for rule, _ in matches:
            label = f"{rule.name} ({labels[source]})"
            if label not in out:
                out.append(label)
    return out


def analyze_symptoms(req: ChatRequest) -> AnalysisResult:
    symptoms = _normalize(req.symptoms)

    # ---- Priority 1: EMERGENCY (symptoms only; never look up doctors) ----
    emergency = _find_keywords(symptoms, EMERGENCY_KEYWORDS)
    if emergency:
        return AnalysisResult(
            priority="HIGH", route="EMERGENCY", specialty=None, matched_keywords=emergency,
            reason=f"Possible life-threatening warning sign: {', '.join(emergency)}.",
        )

    # ---- Analyze symptoms AND existing conditions ----
    matches = {
        "symptoms": find_conditions(req.symptoms),
        "conditions": find_conditions(req.existing_conditions),
    }
    detected = _describe(matches)
    keywords = [kw for source in matches.values() for _, kw in source]

    scores: dict[str, int] = defaultdict(int)
    in_symptoms: set[str] = set()
    for source, found in matches.items():
        for rule, _ in found:
            scores[rule.specialty] += WEIGHTS[(source, rule.kind)]
            if source == "symptoms":
                in_symptoms.add(rule.specialty)

    # ---- Priority 2: SPECIALIST ----
    if req.age < PEDIATRIC_AGE_LIMIT:
        context = f" Relevant context: {'; '.join(detected)}." if detected else ""
        return AnalysisResult(
            priority="MEDIUM", route="SPECIALIST", specialty="Pediatrics",
            specialist_title=SPECIALIST_TITLES["Pediatrics"], matched_keywords=keywords,
            detected_conditions=detected,
            reason=f"Patient is {req.age} years old; children are best seen by a pediatrician.{context}",
        )

    if scores:
        # Highest score; ties go to the department in today's symptoms, then the more serious one.
        best = max(scores, key=lambda sp: (scores[sp], sp in in_symptoms, -TIE_BREAK_ORDER.index(sp)))
        title = SPECIALIST_TITLES[best]
        related = [d for d in detected if _rule_specialty(d) == best]
        return AnalysisResult(
            priority="MEDIUM", route="SPECIALIST", specialty=best, specialist_title=title,
            matched_keywords=keywords, detected_conditions=detected,
            reason=(f"Based on {', '.join(related)}, {with_article(title)} ({best}) is the most suitable doctor. "
                    "This is a routing suggestion, not a diagnosis."),
        )

    # ---- Priority 3: GENERAL PHYSICIAN ----
    long_lasting = req.days_suffering >= LONG_DURATION_DAYS
    return AnalysisResult(
        priority="MEDIUM" if long_lasting else "LOW",
        route="GENERAL_PHYSICIAN", specialty=None, specialist_title="General Physician",
        matched_keywords=[], detected_conditions=[],
        reason=(
            "Symptoms appear common, mild or unclear, with no specialist indications; "
            "a general physician is the right first step."
            + (f" They have lasted {req.days_suffering} days, so please book soon." if long_lasting else "")
        ),
    )


_NAME_TO_SPECIALTY = {rule.name: rule.specialty for rule in CONDITION_RULES}


def _rule_specialty(label: str) -> str | None:
    return _NAME_TO_SPECIALTY.get(label.rsplit(" (", 1)[0])


def detect_emergency(symptoms: str) -> list[str]:
    """Emergency keywords in free text (used as a safety override for the LLM)."""
    return _find_keywords(_normalize(symptoms), EMERGENCY_KEYWORDS)
