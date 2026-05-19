"""
Tests unitaires — AnalysisEngine (Agent 2)
ScienceHub ALECSO

Stratégie : mock de get_cursor() → aucune connexion DB réelle.
"""
import pytest
import pandas as pd
import json
from pathlib import Path
from unittest.mock import patch, MagicMock


# ================================================================== #
#  Config Agent 2 minimale                                             #
# ================================================================== #
@pytest.fixture
def agent2_config(tmp_path):
    stats_dir = tmp_path / "stats"
    data_dir  = tmp_path / "data"
    figs_dir  = tmp_path / "figures"
    stats_dir.mkdir()
    data_dir.mkdir()
    figs_dir.mkdir()
    return {
        "outputs": {
            "stats_dir":   str(stats_dir),
            "data_dir":    str(data_dir),
            "figures_dir": str(figs_dir),
        },
        "analysis": {
            "statistical_tests": {"p_value_threshold": 0.05},
            "clustering": {"n_clusters_range": [3, 5], "silhouette_min": 0.3},
            "temporal": {"rolling_window": 3},
            "visualization": {"color_palette": "colorblind_safe", "dpi": 100},
        },
    }


# ================================================================== #
#  Colonnes des deux tables                                            #
# ================================================================== #
ARTICLE_COLS = [
    "id", "title", "abstract", "authors", "keywords",
    "publication_year", "primary_topic", "source", "pillar", "region",
    "citation_count", "is_arabic", "num_authors", "publication_type",
    "venue", "country_affiliations", "metadata",
]

ENTITY_COLS = [
    "article_id", "entity_type", "normalized_text",
    "confidence", "source_field", "model_used",
]


def _make_article_rows(n=20):
    return [
        (
            i + 1, f"Article {i}", f"Abstract {i}", ["A", "B"], ["NLP"],
            2016 + (i % 10), "Natural Language Processing", "arXiv",
            "Sciences", "Gulf" if i % 2 == 0 else "Maghreb",
            i * 5, i % 2 == 0, 2 + (i % 4), "journal",
            "Venue A", ["QA"], {},
        )
        for i in range(n)
    ]


def _make_entity_rows(n=10):
    return [
        (i + 1, "ORG", f"Inst {i}", 0.9, "abstract", "spacy")
        for i in range(n)
    ]


def _make_mock_cursor(article_rows, entity_rows):
    """
    Crée un mock cursor dont description change selon le numéro d'appel.
    1er fetchall → articles (ARTICLE_COLS)
    2ème fetchall → entités (ENTITY_COLS)
    """
    call_count = {"n": 0}

    mock_cur = MagicMock()
    mock_cur.__enter__ = lambda s: mock_cur
    mock_cur.__exit__  = MagicMock(return_value=False)

    def fetchall_side():
        call_count["n"] += 1
        if call_count["n"] == 1:
            mock_cur.description = [(c,) for c in ARTICLE_COLS]
            return article_rows
        mock_cur.description = [(c,) for c in ENTITY_COLS]
        return entity_rows

    mock_cur.fetchall.side_effect = fetchall_side
    mock_cur.description = [(c,) for c in ARTICLE_COLS]
    return mock_cur


# ================================================================== #
#  Tests chargement données                                            #
# ================================================================== #
class TestLoadData:

    def test_load_data_creates_dataframes(self, agent2_config):
        """load_data() crée df_articles et df_entities non vides."""
        mock_cur = _make_mock_cursor(
            _make_article_rows(20),
            _make_entity_rows(10),
        )

        with patch("agents.agent2_analysis.analysis_engine.get_cursor",
                   return_value=mock_cur), \
             patch("agents.agent2_analysis.analysis_engine.Visualizer"):

            from agents.agent2_analysis.analysis_engine import AnalysisEngine
            engine = AnalysisEngine(agent2_config)
            engine.load_data()

        assert engine.df_articles is not None
        assert len(engine.df_articles) > 0
        assert engine.df_entities is not None
        assert len(engine.df_entities) == 10

    def test_preprocess_adds_region_column(self, agent2_config):
        with patch("agents.agent2_analysis.analysis_engine.Visualizer"):
            from agents.agent2_analysis.analysis_engine import AnalysisEngine
            engine = AnalysisEngine(agent2_config)

        engine.df_articles = pd.DataFrame({
            "publication_year": [2020, 2021, 2022],
            "citation_count":   [10, 20, 30],
            "is_arabic":        [True, False, True],
            "num_authors":      [2, 3, 1],
            "region":           ["Gulf", "International", "Maghreb"],
        })
        engine._preprocess()
        assert "region" in engine.df_articles.columns

    def test_preprocess_filters_out_of_range_years(self, agent2_config):
        with patch("agents.agent2_analysis.analysis_engine.Visualizer"):
            from agents.agent2_analysis.analysis_engine import AnalysisEngine
            engine = AnalysisEngine(agent2_config)

        engine.df_articles = pd.DataFrame({
            "publication_year": [2000, 2020, 2030, 2022],
            "citation_count":   [5, 10, 15, 20],
            "is_arabic":        [True, False, True, False],
            "num_authors":      [1, 2, 3, 4],
            "region":           ["Gulf"] * 4,
        })
        engine._preprocess()
        years = engine.df_articles["publication_year"].tolist()
        assert 2000 not in years
        assert 2030 not in years
        assert 2020 in years

    def test_preprocess_citation_count_numeric(self, agent2_config):
        with patch("agents.agent2_analysis.analysis_engine.Visualizer"):
            from agents.agent2_analysis.analysis_engine import AnalysisEngine
            engine = AnalysisEngine(agent2_config)

        engine.df_articles = pd.DataFrame({
            "publication_year": [2020, 2021],
            "citation_count":   [None, "abc"],
            "is_arabic":        [True, False],
            "num_authors":      [2, 3],
            "region":           ["Gulf", "Maghreb"],
        })
        engine._preprocess()
        assert engine.df_articles["citation_count"].isna().sum() == 0


# ================================================================== #
#  Tests run_module                                                    #
# ================================================================== #
class TestRunModule:

    def _engine_with_data(self, agent2_config):
        with patch("agents.agent2_analysis.analysis_engine.Visualizer"):
            from agents.agent2_analysis.analysis_engine import AnalysisEngine
            engine = AnalysisEngine(agent2_config)

        engine.df_articles = pd.DataFrame({
            "id":               range(1, 21),
            "title":            [f"Article {i}" for i in range(20)],
            "abstract":         [f"Abstract {i}" for i in range(20)],
            "publication_year": [2016 + i % 10 for i in range(20)],
            "citation_count":   [i * 5 for i in range(20)],
            "is_arabic":        [i % 2 == 0 for i in range(20)],
            "num_authors":      [2 + i % 4 for i in range(20)],
            "primary_topic":    ["Natural Language Processing"] * 20,
            "pillar":           ["Sciences"] * 20,
            "region":           ["Gulf" if i % 2 == 0 else "Maghreb" for i in range(20)],
            "source":           ["arXiv"] * 20,
            "language":         ["ar" if i % 2 == 0 else "en" for i in range(20)],
        })
        engine.df_entities = pd.DataFrame({
            "article_id":      range(1, 11),
            "entity_type":     ["ORG"] * 10,
            "normalized_text": [f"Inst {i}" for i in range(10)],
            "confidence":      [0.9] * 10,
            "source_field":    ["abstract"] * 10,
            "model_used":      ["spacy"] * 10,
        })
        return engine

    def test_run_module_unknown_raises(self, agent2_config):
        engine = self._engine_with_data(agent2_config)
        with pytest.raises(ValueError, match="Module inconnu"):
            engine.run_module("unknown_module")

    def test_run_module_descriptive_returns_dict(self, agent2_config):
        engine = self._engine_with_data(agent2_config)
        mock_module = MagicMock()
        mock_module.results = {"summary": "ok"}
        mock_module.compute.return_value = pd.DataFrame({"col": [1, 2]})

        with patch("agents.agent2_analysis.analysis_engine.DescriptiveStats",
                   return_value=mock_module):
            result = engine.run_module("descriptive")

        assert isinstance(result, dict)
        assert "duration_s" in result
        assert result["module"] == "descriptive"

    def test_run_module_saves_results_json(self, agent2_config):
        engine = self._engine_with_data(agent2_config)
        mock_module = MagicMock()
        mock_module.results = {"test": "value"}
        mock_module.compute.return_value = pd.DataFrame({"col": [1]})

        with patch("agents.agent2_analysis.analysis_engine.DescriptiveStats",
                   return_value=mock_module):
            engine.run_module("descriptive")

        json_files = list(Path(agent2_config["outputs"]["stats_dir"]).glob("*.json"))
        assert len(json_files) > 0


# ================================================================== #
#  Tests run_all                                                       #
# ================================================================== #
class TestRunAll:

    def _engine_with_data(self, agent2_config):
        with patch("agents.agent2_analysis.analysis_engine.Visualizer"):
            from agents.agent2_analysis.analysis_engine import AnalysisEngine
            engine = AnalysisEngine(agent2_config)

        engine.df_articles = pd.DataFrame({
            "id":               range(1, 11),
            "title":            [f"T{i}" for i in range(10)],
            "abstract":         [f"A{i}" for i in range(10)],
            "publication_year": [2016 + i for i in range(10)],
            "citation_count":   [i * 2 for i in range(10)],
            "is_arabic":        [i % 2 == 0 for i in range(10)],
            "num_authors":      [2] * 10,
            "primary_topic":    ["Natural Language Processing"] * 10,
            "pillar":           ["Sciences"] * 10,
            "region":           ["Gulf"] * 10,
            "source":           ["arXiv"] * 10,
            "language":         ["en"] * 10,
        })
        engine.df_entities = pd.DataFrame(columns=[
            "article_id", "entity_type", "normalized_text",
            "confidence", "source_field", "model_used"
        ])
        return engine

    def test_run_all_continues_after_module_failure(self, agent2_config):
        engine = self._engine_with_data(agent2_config)

        def mock_run_module(name, **kwargs):
            # run_all() passe article_ids= et since_date= en kwargs
            if name == "descriptive":
                raise RuntimeError("Simulated failure")
            return {"module": name, "duration_s": 0.1, "timestamp": "2026"}

        with patch.object(engine, "run_module", side_effect=mock_run_module):
            rapport = engine.run_all()

        assert "error" in rapport["descriptive"]
        assert "error" not in rapport.get("temporal", {})

    def test_run_all_returns_total_duration(self, agent2_config):
        engine = self._engine_with_data(agent2_config)

        with patch.object(engine, "run_module",
                          side_effect=lambda n, **kw: {"module": n, "duration_s": 0.01,
                                                       "timestamp": "2026"}):
            rapport = engine.run_all()

        assert "total_duration_s" in rapport
        assert rapport["total_duration_s"] >= 0

    def test_run_all_saves_global_report(self, agent2_config):
        engine = self._engine_with_data(agent2_config)

        with patch.object(engine, "run_module",
                          side_effect=lambda n, **kw: {"module": n, "duration_s": 0.01,
                                                       "timestamp": "2026"}):
            engine.run_all()

        json_files = list(Path(agent2_config["outputs"]["stats_dir"]).glob("global*.json"))
        assert len(json_files) == 1