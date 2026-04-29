"""
Query Parser — Détection langue + intention + filtres
ScienceHub ALECSO — Agent 4
"""
import re
from typing import Dict, List
from loguru import logger

try:
    from langdetect import detect, LangDetectException
    LANGDETECT_OK = True
except ImportError:
    LANGDETECT_OK = False
    logger.warning("[Parser] langdetect non installé, détection par regex uniquement.")


# ------------------------------------------------------------------ #
#  Dictionnaires de référence                                          #
# ------------------------------------------------------------------ #
PILLARS = {
    "sciences": "Sciences", "science": "Sciences",
    "éducation": "Éducation", "education": "Éducation", "التعليم": "Éducation",
    "culture": "Culture", "الثقافة": "Culture",
}

REGIONS = {
    "gulf": "Gulf", "golfe": "Gulf", "خليج": "Gulf", "الخليج": "Gulf",
    "maghreb": "Maghreb", "مغرب": "Maghreb", "المغرب": "Maghreb",
    "mashreq": "Mashreq", "مشرق": "Mashreq", "المشرق": "Mashreq",
    "levant": "Levant", "شام": "Levant", "الشام": "Levant",
}

TOPICS_KW = {
    "nlp": "Natural Language Processing",
    "natural language": "Natural Language Processing",
    "traitement du langage": "Natural Language Processing",
    "معالجة اللغة": "Natural Language Processing",
    "machine learning": "Machine Learning",
    "apprentissage automatique": "Machine Learning",
    "تعلم الآلة": "Machine Learning",
    "deep learning": "Machine Learning",
    "computer vision": "Computer Vision",
    "vision": "Computer Vision",
    "education technology": "Education Technology",
    "technologie éducative": "Education Technology",
    "healthcare": "Healthcare AI",
    "santé": "Healthcare AI",
    "صحة": "Healthcare AI",
    "speech": "Speech Processing",
    "parole": "Speech Processing",
    "كلام": "Speech Processing",
    "cybersecurity": "Cybersecurity",
    "cybersécurité": "Cybersecurity",
    "robotics": "Robotics",
    "robotique": "Robotics",
    "data science": "Data Science",
}

ARABIC_KEYWORDS = [
    "arabe", "arabic", "arabophone", "arabes",
    "عربي", "عربية", "arabophones",
]

INTENT_PATTERNS = {
    "trend":   ["tendance", "évolution", "trend", "croissance", "growth", "تطور", "اتجاه", "نمو"],
    "compare": ["comparer", "compare", "vs", "versus", "différence", "difference", "مقارنة", "مقارنة بين"],
    "list":    ["liste", "list", "quels", "quelles", "what are", "who", "qui", "ما هي", "من هم"],
    "explain": ["explique", "explain", "pourquoi", "why", "comment", "how", "لماذا", "كيف"],
    "stats":   ["statistique", "statistics", "combien", "how many", "كم عدد", "نسبة"],
}


class QueryParser:
    """Analyse la question utilisateur : langue, intention, filtres SQL."""

    def parse(self, question: str, history: List[Dict] = []) -> Dict:
        lang = self._detect_language(question)
        intent = self._detect_intent(question)
        filters = self._extract_filters(question)

        logger.debug(f"[Parser] lang={lang}, intent={intent}, filters={filters}")
        return {
            "language": lang,
            "intent": intent,
            "filters": filters,
            "original": question,
        }

    # ------------------------------------------------------------------ #
    #  Détection de langue                                                 #
    # ------------------------------------------------------------------ #
    def _detect_language(self, text: str) -> str:
        # Détection rapide par script arabe
        if re.search(r'[\u0600-\u06FF]', text):
            return "ar"
        # langdetect pour FR / EN
        if LANGDETECT_OK:
            try:
                lang = detect(text)
                if lang in ("fr", "en"):
                    return lang
            except LangDetectException:
                pass
        # Heuristique FR basique
        fr_markers = ["quels", "quelles", "comment", "pourquoi", "est-ce", "les", "des", "quelle"]
        if any(m in text.lower() for m in fr_markers):
            return "fr"
        return "en"

    # ------------------------------------------------------------------ #
    #  Détection d'intention                                               #
    # ------------------------------------------------------------------ #
    def _detect_intent(self, text: str) -> str:
        text_lower = text.lower()
        for intent, keywords in INTENT_PATTERNS.items():
            if any(kw in text_lower for kw in keywords):
                return intent
        return "search"

    # ------------------------------------------------------------------ #
    #  Extraction de filtres                                               #
    # ------------------------------------------------------------------ #
    def _extract_filters(self, text: str) -> Dict:
        text_lower = text.lower()
        filters = {}

        # Années (2016–2026)
        years = re.findall(r'\b(201[6-9]|202[0-5])\b', text)
        if len(years) >= 2:
            filters["year_from"] = int(min(years))
            filters["year_to"] = int(max(years))
        elif len(years) == 1:
            filters["year_from"] = int(years[0])

        # Focus arabe
        if any(kw in text_lower for kw in ARABIC_KEYWORDS):
            filters["is_arabic"] = True

        # Pilier ALECSO
        for kw, val in PILLARS.items():
            if kw in text_lower:
                filters["pillar"] = val
                break

        # Région
        for kw, val in REGIONS.items():
            if kw in text_lower:
                filters["region"] = val
                break

        # Thématique
        for kw, val in TOPICS_KW.items():
            if kw in text_lower:
                filters["topic"] = val
                break

        return filters
