"""
Tests unitaires — QueryParser
ScienceHub ALECSO — Agent 4

Couvre :
  - Détection de langue (FR / EN / AR)
  - Détection d'intention (trend / compare / list / explain / stats / search)
  - Extraction de filtres (années, pilier, région, topic, focus arabe)
  - Pipeline parse() complet

Aucune dépendance DB — tests 100% isolés.
"""
# ══════════════════════════════════════════════════════════════════════════════
# GESTION DU PYTHON PATH 
# ══════════════════════════════════════════════════════════════════════════════
from pathlib import Path
import sys


CURRENT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = CURRENT_DIR.parent.parent  # Remonte à sciencehub_agents/
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
    
import pytest
from agents.agent4_chatbot.query_parser import QueryParser

@pytest.fixture
def parser():
    return QueryParser()


# ================================================================== #
#  Détection de langue                                                 #
# ================================================================== #
class TestLanguageDetection:

    def test_arabic_detected_by_script(self, parser):
        """Le script arabe Unicode est détecté immédiatement sans langdetect."""
        assert parser._detect_language("ما هي أبرز مؤسسات البحث العربية؟") == "ar"

    def test_arabic_mixed_with_latin(self, parser):
        """Même une seule lettre arabe dans le texte → langue arabe."""
        assert parser._detect_language("NLP في العالم العربي") == "ar"

    def test_french_detected_by_heuristic(self, parser):
        """Les marqueurs français ('quels', 'comment', 'les') triggent FR."""
        assert parser._detect_language("Quels sont les articles publiés en 2022 ?") == "fr"

    def test_french_marker_comment(self, parser):
        assert parser._detect_language("Comment évolue la recherche arabophone ?") == "fr"

    def test_english_default(self, parser):
        """Sans marqueurs FR ni script arabe → anglais par défaut."""
        assert parser._detect_language("machine learning advances in NLP") == "en"

    def test_empty_string_returns_english(self, parser):
        result = parser._detect_language("")
        assert result in ("en", "fr")   # pas d'exception


# ================================================================== #
#  Détection d'intention                                               #
# ================================================================== #
class TestIntentDetection:

    def test_trend_intent_french(self, parser):
        assert parser._detect_intent("Quelle est l'évolution du NLP arabe ?") == "trend"

    def test_trend_intent_english(self, parser):
        assert parser._detect_intent("What is the growth trend in Arabic NLP?") == "trend"

    def test_trend_intent_arabic(self, parser):
        assert parser._detect_intent("ما هو تطور البحث العلمي؟") == "trend"

    def test_compare_intent(self, parser):
        assert parser._detect_intent("Compare Gulf vs Maghreb publications") == "compare"

    def test_compare_intent_french(self, parser):
        assert parser._detect_intent("Comparer les publications arabes et internationales") == "compare"

    def test_list_intent(self, parser):
        assert parser._detect_intent("Quels sont les principaux topics ?") == "list"

    def test_explain_intent(self, parser):
        assert parser._detect_intent("Comment fonctionne le clustering ?") == "explain"

    def test_stats_intent(self, parser):
        assert parser._detect_intent("Combien d'articles publiés en 2022 ?") == "stats"

    def test_default_search_intent(self, parser):
        """Sans mot-clé reconnu → intention par défaut = search."""
        assert parser._detect_intent("Arabic NLP QCRI publications") == "search"


# ================================================================== #
#  Extraction de filtres                                               #
# ================================================================== #
class TestFilterExtraction:

    def test_year_range_two_years(self, parser):
        """Deux années → year_from et year_to."""
        filters = parser._extract_filters("publications between 2020 and 2024")
        assert filters["year_from"] == 2020
        assert filters["year_to"] == 2024

    def test_year_single(self, parser):
        """Une seule année → uniquement year_from."""
        filters = parser._extract_filters("articles in 2022")
        assert filters["year_from"] == 2022
        assert "year_to" not in filters

    def test_year_out_of_range_ignored(self, parser):
        """Les années hors corpus (2016–2026) ne sont pas capturées."""
        filters = parser._extract_filters("publications in 2010 or 2030")
        assert "year_from" not in filters

    def test_arabic_focus_filter(self, parser):
        filters = parser._extract_filters("quelles sont les publications arabophones ?")
        assert filters.get("is_arabic") is True

    def test_arabic_focus_english(self, parser):
        filters = parser._extract_filters("arabic publications in NLP")
        assert filters.get("is_arabic") is True

    def test_pillar_sciences(self, parser):
        filters = parser._extract_filters("publications in sciences domain")
        assert filters.get("pillar") == "Sciences"

    def test_pillar_education(self, parser):
        filters = parser._extract_filters("recherches en éducation")
        assert filters.get("pillar") == "Éducation"

    def test_region_gulf(self, parser):
        filters = parser._extract_filters("publications from Gulf region")
        assert filters.get("region") == "Gulf"

    def test_region_maghreb(self, parser):
        filters = parser._extract_filters("recherches du Maghreb")
        assert filters.get("region") == "Maghreb"

    def test_region_arabic(self, parser):
        filters = parser._extract_filters("ابحاث الخليج العربي")
        assert filters.get("region") == "Gulf"

    def test_topic_nlp(self, parser):
        filters = parser._extract_filters("NLP advances in Arabic")
        assert filters.get("topic") == "Natural Language Processing"

    def test_topic_machine_learning(self, parser):
        filters = parser._extract_filters("machine learning models for Arabic")
        assert filters.get("topic") == "Machine Learning"

    def test_no_filters_on_generic_query(self, parser):
        """Question générique sans entités → pas de filtres."""
        filters = parser._extract_filters("tell me about research")
        assert filters == {}

    def test_multiple_filters_combined(self, parser):
        """Plusieurs filtres dans la même question."""
        filters = parser._extract_filters(
            "arabic NLP publications from Gulf between 2020 and 2023"
        )
        assert filters.get("is_arabic") is True
        assert filters.get("region") == "Gulf"
        assert filters.get("year_from") == 2020
        assert filters.get("year_to") == 2023
        assert filters.get("topic") == "Natural Language Processing"


# ================================================================== #
#  Pipeline parse() complet                                            #
# ================================================================== #
class TestParseComplete:

    def test_parse_returns_required_keys(self, parser):
        result = parser.parse("Quels sont les articles NLP arabes ?")
        assert "language" in result
        assert "intent" in result
        assert "filters" in result
        assert "original" in result

    def test_parse_preserves_original_question(self, parser):
        q = "Compare Gulf vs Maghreb in 2022"
        result = parser.parse(q)
        assert result["original"] == q

    def test_parse_arabic_question_full(self, parser):
        result = parser.parse("ما هي أبرز الأبحاث في معالجة اللغة العربية؟")
        assert result["language"] == "ar"

    def test_parse_with_history_does_not_crash(self, parser):
        """L'historique est accepté sans erreur même s'il n'est pas encore utilisé."""
        history = [
            {"role": "user", "content": "Tell me about NLP"},
            {"role": "assistant", "content": "NLP is a field..."},
        ]
        result = parser.parse("And what about Arabic NLP?", history=history)
        assert result["language"] in ("en", "fr", "ar")
