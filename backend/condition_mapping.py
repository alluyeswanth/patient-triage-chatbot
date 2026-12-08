"""Disease / symptom -> specialist mapping (single place to maintain).

Each rule maps keywords to ONE department (the `specialty` stored in SQLite).
kind = "disease"  : a named disease/condition (e.g. "cancer", "hiv").
kind = "symptom"  : a symptom strongly linked to one department (e.g. "rash").

To add a mapping, add a ConditionRule here. Nothing else needs to change.
"""
from dataclasses import dataclass

# Department (DB specialty value) -> specialist title shown to patients.
SPECIALIST_TITLES: dict[str, str] = {
    "Cardiology": "Cardiologist",
    "Dermatology": "Dermatologist",
    "Orthopedics": "Orthopedist",
    "Neurology": "Neurologist",
    "ENT": "ENT Specialist",
    "Gastroenterology": "Gastroenterologist",
    "Pediatrics": "Pediatrician",
    "Oncology": "Oncologist",
    "Infectious Disease": "Infectious Disease Specialist",
    "Endocrinology": "Endocrinologist",
    "Nephrology": "Nephrologist",
    "Pulmonology": "Pulmonologist",
    "Urology": "Urologist",
    "Gynecology": "Gynecologist",
    "Psychiatry": "Psychiatrist",
    "Ophthalmology": "Ophthalmologist",
    "Rheumatology": "Rheumatologist",
}

# Used only to break exact score ties: more serious departments first.
TIE_BREAK_ORDER = [
    "Oncology", "Infectious Disease", "Cardiology", "Nephrology", "Neurology",
    "Pulmonology", "Endocrinology", "Gastroenterology", "Psychiatry", "Rheumatology",
    "Urology", "Gynecology", "Ophthalmology", "Orthopedics", "Dermatology", "ENT", "Pediatrics",
]


@dataclass(frozen=True)
class ConditionRule:
    name: str              # human-readable condition, shown as "detected context"
    specialty: str         # department, must be a key of SPECIALIST_TITLES
    kind: str              # "disease" | "symptom"
    keywords: tuple[str, ...]


def _d(name, specialty, *keywords):
    return ConditionRule(name, specialty, "disease", keywords)


def _s(name, specialty, *keywords):
    return ConditionRule(name, specialty, "symptom", keywords)


CONDITION_RULES: list[ConditionRule] = [
    # ---- Oncology ----
    _d("Skin cancer", "Oncology", "skin cancer", "melanoma"),
    _d("Cancer / tumor", "Oncology", "cancer", "tumor", "tumour", "malignancy", "carcinoma",
       "leukemia", "leukaemia", "lymphoma", "chemotherapy", "chemo", "metastasis"),
    _s("Unexplained lump", "Oncology", "unusual lump", "lump"),
    # ---- Infectious Disease ----
    _d("HIV/AIDS", "Infectious Disease", "hiv", "aids", "hiv positive"),
    _d("Tuberculosis", "Infectious Disease", "tuberculosis", "tb"),
    _d("Hepatitis B/C", "Gastroenterology", "hepatitis"),
    # ---- Cardiology ----
    _d("Heart disease", "Cardiology", "heart disease", "heart failure", "coronary artery disease",
       "angina", "heart condition", "arrhythmia", "previous heart attack"),
    _d("High blood pressure", "Cardiology", "high blood pressure", "hypertension", "bp"),
    _s("Heart-related symptom", "Cardiology", "palpitations", "irregular heartbeat", "racing heart",
       "heart murmur", "swollen ankles"),
    # ---- Endocrinology ----
    _d("Diabetes", "Endocrinology", "diabetes", "diabetic", "high blood sugar", "type 1 diabetes",
       "type 2 diabetes"),
    _d("Thyroid disorder", "Endocrinology", "thyroid", "hypothyroidism", "hyperthyroidism", "goiter"),
    # ---- Nephrology / Urology ----
    _d("Kidney stones", "Urology", "kidney stones", "kidney stone", "renal stones"),
    _d("Kidney disease", "Nephrology", "kidney disease", "chronic kidney disease", "ckd",
       "kidney failure", "renal failure", "dialysis"),
    _d("Prostate problem", "Urology", "prostate", "enlarged prostate"),
    _s("Urinary symptom", "Urology", "blood in urine", "painful urination", "frequent urination"),
    # ---- Pulmonology ----
    _d("Asthma", "Pulmonology", "asthma", "asthmatic"),
    _d("COPD", "Pulmonology", "copd", "emphysema", "chronic bronchitis"),
    _s("Chronic breathing symptom", "Pulmonology", "wheezing", "chronic cough"),
    # ---- Dermatology ----
    _d("Skin infection", "Dermatology", "skin infection", "cellulitis", "fungal infection", "ringworm"),
    _d("Psoriasis", "Dermatology", "psoriasis"),
    _d("Eczema", "Dermatology", "eczema"),
    _s("Skin symptom", "Dermatology", "rash", "acne", "itchy skin", "skin", "mole", "hives",
       "hair loss"),
    # ---- Rheumatology / Orthopedics ----
    _d("Arthritis", "Rheumatology", "arthritis", "rheumatoid arthritis", "osteoarthritis", "lupus",
       "gout"),
    _d("Bone fracture", "Orthopedics", "fracture", "broken bone", "fractured"),
    _s("Bone or joint symptom", "Orthopedics", "joint pain", "back pain", "knee pain",
       "shoulder pain", "neck pain", "sprain", "bone", "hip pain", "ankle pain"),
    # ---- Neurology ----
    _d("Migraine", "Neurology", "migraine", "migraines"),
    _d("Epilepsy", "Neurology", "epilepsy", "epileptic"),
    _d("Parkinson's disease", "Neurology", "parkinson's", "parkinsons", "parkinson"),
    _s("Neurological symptom", "Neurology", "numbness", "tingling", "dizziness", "dizzy",
       "vertigo", "tremor", "memory loss"),
    # ---- Gastroenterology ----
    _d("Gastritis", "Gastroenterology", "gastritis"),
    _d("Liver disease", "Gastroenterology", "liver disease", "cirrhosis", "fatty liver", "jaundice"),
    _d("Ulcer", "Gastroenterology", "ulcer", "ulcers", "peptic ulcer", "stomach ulcer"),
    _s("Digestive symptom", "Gastroenterology", "abdominal pain", "stomach pain", "acid reflux",
       "heartburn", "constipation", "blood in stool", "bloating", "indigestion"),
    # ---- ENT ----
    _d("Sinusitis", "ENT", "sinusitis", "sinus infection"),
    _d("Hearing problem", "ENT", "hearing aid", "hearing aids", "hearing loss", "hearing problem", "hard of hearing", "deafness"),
    _s("Ear, nose or throat symptom", "ENT", "ear pain", "earache", "ringing in ears", "tinnitus",
       "sinus", "tonsil", "nosebleed", "blocked nose"),
    # ---- Gynecology ----
    _d("PCOS", "Gynecology", "pcos", "pcod", "polycystic ovary"),
    _d("Endometriosis", "Gynecology", "endometriosis"),
    _s("Gynecological symptom", "Gynecology", "irregular periods", "missed period", "pelvic pain",
       "heavy periods"),
    # ---- Psychiatry ----
    _d("Depression", "Psychiatry", "depression", "depressed"),
    _d("Anxiety disorder", "Psychiatry", "anxiety", "panic attacks", "panic disorder"),
    # ---- Ophthalmology ----
    _d("Eye disease", "Ophthalmology", "glaucoma", "cataract", "eye disease", "macular degeneration",
       "conjunctivitis"),
    _s("Eye symptom", "Ophthalmology", "blurred vision", "blurry vision", "eye pain", "red eye",
       "vision loss"),
]

# Scoring: where a keyword was found x what kind of rule it is.
WEIGHTS = {
    ("symptoms", "disease"): 3,     # patient names a disease in their complaint
    ("symptoms", "symptom"): 2,     # department-specific symptom
    ("conditions", "disease"): 2,   # known existing disease = relevant context
    ("conditions", "symptom"): 1,   # e.g. "chronic back pain" listed as a condition
}


def with_article(title: str) -> str:
    """'Oncologist' -> 'an Oncologist', 'Cardiologist' -> 'a Cardiologist'."""
    return f"{'an' if title[:1].upper() in 'AEIOU' else 'a'} {title}"
