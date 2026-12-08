"""Rule-based routing: 36 symptom examples across all three routes."""
import pytest

from schemas import ChatRequest
from symptom_analyzer import analyze_symptoms


def req(symptoms, age=35, days=2):
    return ChatRequest(patient_id="P1", age=age, gender="male", symptoms=symptoms, days_suffering=days)


EMERGENCY_CASES = [
    "severe chest pain spreading to my left arm",
    "difficulty breathing since this morning",
    "shortness of breath and sweating",
    "I can't breathe properly",
    "my father is unconscious",
    "had a seizure an hour ago",
    "face drooping and slurred speech",
    "severe bleeding from a cut that won't stop",
    "coughing up blood",
    "vomiting blood twice",
    "feeling suicidal",
    "throat swelling after eating peanuts",
]

GP_CASES = [
    "mild fever and runny nose",
    "cough and cold for two days",
    "sore throat",
    "feeling tired and weak",
    "body ache and mild headache",
    "nausea after lunch",
    "I just don't feel well",
    "sneezing a lot",
    "no chest pain, just a mild cold",   # negation must not trigger emergency
]

SPECIALIST_CASES = [
    ("heart palpitations at night", "Cardiology"),
    ("high blood pressure readings at home", "Cardiology"),
    ("itchy skin rash on my arms", "Dermatology"),
    ("acne getting worse", "Dermatology"),
    ("knee pain when climbing stairs", "Orthopedics"),
    ("lower back pain for weeks", "Orthopedics"),
    ("frequent migraine attacks", "Neurology"),
    ("numbness and tingling in my fingers", "Neurology"),
    ("ear pain and hearing loss", "ENT"),
    ("blocked sinus and nosebleed", "ENT"),
    ("acid reflux and heartburn after meals", "Gastroenterology"),
    ("stomach pain and bloating", "Gastroenterology"),
]


@pytest.mark.parametrize("symptoms", EMERGENCY_CASES)
def test_emergency_routing(symptoms):
    result = analyze_symptoms(req(symptoms))
    assert result.route == "EMERGENCY"
    assert result.priority == "HIGH"
    assert result.specialty is None


@pytest.mark.parametrize("symptoms", GP_CASES)
def test_general_physician_routing(symptoms):
    result = analyze_symptoms(req(symptoms))
    assert result.route == "GENERAL_PHYSICIAN"
    assert result.specialty is None


@pytest.mark.parametrize("symptoms,specialty", SPECIALIST_CASES)
def test_specialist_routing(symptoms, specialty):
    result = analyze_symptoms(req(symptoms))
    assert result.route == "SPECIALIST"
    assert result.specialty == specialty
    assert result.priority == "MEDIUM"


def test_child_goes_to_pediatrics():
    result = analyze_symptoms(req("fever and cough", age=6))
    assert (result.route, result.specialty) == ("SPECIALIST", "Pediatrics")


def test_child_emergency_is_still_emergency():
    assert analyze_symptoms(req("difficulty breathing", age=4)).route == "EMERGENCY"


def test_long_lasting_mild_symptoms_raise_priority():
    result = analyze_symptoms(req("tired all the time", days=20))
    assert result.route == "GENERAL_PHYSICIAN"
    assert result.priority == "MEDIUM"


def test_whole_word_matching_only():
    # "skinny" must not match the Dermatology keyword "skin"
    assert analyze_symptoms(req("feeling skinny and tired")).route == "GENERAL_PHYSICIAN"


def test_at_least_30_examples():
    assert len(EMERGENCY_CASES) + len(GP_CASES) + len(SPECIALIST_CASES) >= 30
