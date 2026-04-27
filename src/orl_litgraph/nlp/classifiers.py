"""Эвристические классификаторы (без обученных моделей)."""

from __future__ import annotations

import re

ENT_SUBFIELD_KEYWORDS: dict[str, list[str]] = {
    "rhinology": [
        "rhinosinusitis", "sinusitis", "nasal", "sinus", "rhinitis", "polyp", "rhinology",
        "ринит", "синусит", "риносинусит", "полип",
    ],
    "otology": [
        "otitis", "tympanic", "middle ear", "mastoid", "cholesteatoma", "ear drum",
        "отит", "барабанная", "сосцевидн",
    ],
    "audiology": [
        "hearing loss", "audiometry", "audiogram", "tinnitus", "presbycusis",
        "тугоухост", "аудиометр", "тиннитус",
    ],
    "laryngology": [
        "laryngeal", "vocal fold", "vocal cord", "dysphonia", "larynx", "voice disorder",
        "гортан", "голосов", "дисфон",
    ],
    "head_and_neck_oncology": [
        "head and neck cancer", "oropharynx", "hypopharynx", "laryngeal carcinoma",
        "thyroid cancer", "head neck oncology", "squamous cell carcinoma",
        "опухол", "рак гортан", "рак щитовидн", "плоскоклеточн",
    ],
    "pediatric_ent": [
        "pediatric", "children", "child", "adenoid", "tonsillectomy",
        "детск", "аденоид", "тонзиллэктом",
    ],
    "sleep_medicine": [
        "obstructive sleep apnea", "osa", "snoring", "sleep disordered breathing",
        "апно", "храп",
    ],
    "vestibular": [
        "vestibular", "vertigo", "menieres", "bppv", "balance disorder",
        "вестибулярн", "головокружен",
    ],
    "surgery": [
        "endoscopic sinus surgery", "ess", "tonsillectomy", "septoplasty", "rhinoplasty",
        "fess", "stapedectomy",
        "септопласт", "ринопласт",
    ],
    "imaging": [
        "ct scan", "mri", "radiomics", "imaging", "computed tomography", "ультразвук",
        "кт", "мрт", "лучев",
    ],
    "ai_ml": [
        "artificial intelligence", "machine learning", "deep learning", "neural network",
        "convolutional", "transformer", "radiomics", "natural language processing",
        "искусственный интеллект", "машинн", "нейросет",
    ],
}

STUDY_TYPE_RULES: list[tuple[str, list[str]]] = [
    ("systematic_review", ["systematic review", "prisma", "систематический обзор"]),
    ("meta_analysis", ["meta-analysis", "metaanalysis", "мета-анализ", "метаанализ"]),
    ("randomized_trial", [
        "randomized controlled trial", "randomised controlled trial", "rct",
        "double-blind", "placebo-controlled", "рандомизированн",
    ]),
    ("cohort", ["cohort study", "prospective cohort", "retrospective cohort", "когортн"]),
    ("case_control", ["case-control", "case control study", "случай-контрол"]),
    ("cross_sectional", ["cross-sectional", "поперечн"]),
    ("case_report", ["case report", "case series", "клинический случай"]),
    ("technical_note", ["technical note", "technique paper", "техническая заметк"]),
    ("guideline", ["guideline", "consensus statement", "рекомендации"]),
    ("diagnostic_accuracy", [
        "diagnostic accuracy", "sensitivity and specificity", "auc",
        "чувствительность и специфичность",
    ]),
    ("review", ["narrative review", "review", "обзор"]),
]

EVIDENCE_RULES: list[tuple[str, list[str]]] = [
    ("high", ["systematic review", "meta-analysis", "rct", "randomized controlled trial",
              "систематический обзор", "мета-анализ", "рандомизированн"]),
    ("moderate", ["cohort", "prospective", "когортн", "проспективн"]),
    ("low", ["case-control", "cross-sectional", "случай-контрол", "поперечн"]),
    ("very_low", ["case report", "case series", "клинический случай"]),
]


def _normalize(text: str | None) -> str:
    return (text or "").lower()


def classify_ent_subfield(title: str | None, abstract: str | None,
                          mesh_terms: list[str] | None = None) -> str:
    blob = " ".join([_normalize(title), _normalize(abstract), " ".join(mesh_terms or []).lower()])
    if not blob.strip():
        return "general_ent"
    scores: dict[str, int] = {}
    for field, kws in ENT_SUBFIELD_KEYWORDS.items():
        s = 0
        for kw in kws:
            if kw in blob:
                s += 1
        if s > 0:
            scores[field] = s
    if not scores:
        return "general_ent"
    return max(scores, key=lambda k: scores[k])


def classify_study_type(title: str | None, abstract: str | None) -> str:
    blob = " ".join([_normalize(title), _normalize(abstract)])
    if not blob.strip():
        return "unknown"
    for st, kws in STUDY_TYPE_RULES:
        for kw in kws:
            if kw in blob:
                return st
    return "unknown"


def classify_ai_method(title: str | None, abstract: str | None) -> str | None:
    blob = " ".join([_normalize(title), _normalize(abstract)])
    methods = []
    if re.search(r"convolutional|cnn", blob):
        methods.append("CNN")
    if re.search(r"transformer", blob):
        methods.append("Transformer")
    if re.search(r"random forest", blob):
        methods.append("Random Forest")
    if re.search(r"\bxgboost\b|gradient boost", blob):
        methods.append("Gradient Boosting")
    if re.search(r"support vector|\bsvm\b", blob):
        methods.append("SVM")
    if re.search(r"deep learning|нейросет", blob) and "CNN" not in methods:
        methods.append("Deep Learning")
    if re.search(r"machine learning|машинн", blob) and not methods:
        methods.append("Machine Learning")
    if re.search(r"radiomics|радиомик", blob):
        methods.append("Radiomics")
    return ", ".join(methods) if methods else None
