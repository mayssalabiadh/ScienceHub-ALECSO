"""
conftest.py — Fixtures partagées pytest
ScienceHub ALECSO — Tests unitaires

Lancement :
    pytest tests/ -v
    pytest tests/ -v --tb=short
"""
import pytest


# ── Config minimale Agent 4 (sans DB, sans fichiers) ─────────────────
@pytest.fixture
def agent4_config():
    """Config minimale pour instancier ArticleRetriever sans connexion réelle."""
    return {
        "retrieval": {"top_k": 5, "min_score": 0.0},
        "embeddings": {
            "enabled": False,   # désactivé pour les tests (pas de modèle à charger)
            "model": "all-MiniLM-L6-v2",
            "top_k": 5,
            "min_score": 0.25,
            "cache_path": "/tmp/test_embeddings_cache.npz",
        },
        "outputs": {"agent2_path": "/tmp/fake_agent2"},
        "retrieval_keywords": {
            "trend":    ["tendance", "évolution", "trend", "2020", "2021", "2022", "2023", "2024"],
            "compare":  ["arabe", "arabic", "compare", "vs", "مقارنة"],
            "cluster":  ["thème", "topic", "cluster"],
            "stats":    ["statistique", "p-value"],
            "entity":   ["institution", "model", "dataset"],
            "person":   ["auteur", "chercheur"],
            "relation": ["collaboration", "partenariat"],
        },
        "corpus_fallback": {
            "total": 13816, "arabic": 3487,
            "year_min": 2016, "year_max": 2025,
            "topics": 11, "regions": 4,
        },
        "agent2_files": {
            "descriptive_stats":    "descriptive_stats.csv",
            "temporal_trends":      "temporal_trends.csv",
            "comparative_analysis": "comparative_analysis.csv",
            "cluster_summaries":    "cluster_summaries.csv",
            "stats_dir":            "stats",
        },
    }


# ── Article fictif réutilisable ───────────────────────────────────────
@pytest.fixture
def fake_article():
    return {
        "id": 1,
        "title": "Arabic NLP advances in Gulf region",
        "abstract": "This paper presents advances in Arabic natural language processing.",
        "authors": ["Ali Hassan", "Sara Ahmed"],
        "keywords": ["NLP", "Arabic", "Gulf"],
        "publication_year": 2022,
        "source": "arXiv",
        "doi": "10.1234/test",
        "url": "https://arxiv.org/abs/test",
        "is_arabic_focused": True,
        "primary_topic": "Natural Language Processing",
        "pillar": "Sciences",
        "region": "Gulf",
        "citations_count": 42,
        "score": 0.75,
    }
