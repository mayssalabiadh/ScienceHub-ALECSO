"""
Tests unitaires — Agent 1 : EntityExtractor
ScienceHub ALECSO
VERSION FINALE STABLE :
- time.monotonic() mocké avec return_value dynamique (pas de StopIteration)
- Mock complet du curseur DB avec connection.encoding
- _save_entities/_save_relations mockés pour éviter les contraintes FK
"""
import sys
import pytest
import pandas as pd
from pathlib import Path
from unittest.mock import patch, MagicMock, call
import time

# =============================================================================
# Fixtures
# =============================================================================

@pytest.fixture
def agent1_config(tmp_path):
    return {
        "extraction": {
            "depth": "full",
            "spacy_model": "en_core_web_md",
            "bert_model": "dslim/bert-base-NER",
            "sbert_model": "all-MiniLM-L6-v2",
            "min_abstract_words": 50,
            "ocr_max_pages": 20,
            "batch_size": 32,
            "ner_confidence_min": 0.70,
            "lang_detect_min": 0.80,
        },
        "database": {"batch_commit_size": 500},
        "outputs": {
            "logs_dir": str(tmp_path / "logs"),
            "stats_dir": str(tmp_path / "stats"),
        },
        "thresholds": {
            "ner_confidence_min": 0.70,
            "lang_detect_min": 0.80,
        },
    }


@pytest.fixture
def fake_article():
    return {
        "id": 1,
        "title": "Arabic NLP with AraBERT",
        "abstract": "This paper presents AraBERT. " * 10,
        "authors": "Wissam Antoun",
        "keywords": "Arabic NLP, BERT",
        "publication_year": 2021,
        "source": "arXiv",
        "is_arabic_focused": True,
        "primary_topic": "NER",
        "pdf_local_path": None,
        "pdf_downloaded": False,
        "language": "en",
    }


@pytest.fixture
def fake_article_with_pdf(tmp_path, fake_article):
    pdf_path = tmp_path / "article_1.pdf"
    pdf_path.write_bytes(b"%PDF-1.4 fake")
    return {**fake_article, "pdf_local_path": str(pdf_path), "pdf_downloaded": True}


# =============================================================================
# Helpers
# =============================================================================

def _nlp_modules_mock():
    mock_spacy = MagicMock()
    mock_spacy.load.return_value = MagicMock()
    mock_transformers = MagicMock()
    mock_transformers.pipeline.return_value = MagicMock()
    return {"spacy": mock_spacy, "transformers": mock_transformers}


def _make_extractor(config):
    mocks = _nlp_modules_mock()
    with patch.dict(sys.modules, mocks):
        import importlib
        if "agents.agent1_extraction.entity_extraction" in sys.modules:
            importlib.reload(sys.modules["agents.agent1_extraction.entity_extraction"])
        from agents.agent1_extraction.entity_extraction import EntityExtractor
        return EntityExtractor(config)


def _make_mock_cursor(fetch_rows=None):
    """Mock complet du curseur avec connection.encoding pour psycopg2"""
    mock_cur = MagicMock()
    mock_cur.__enter__ = lambda s: mock_cur
    mock_cur.__exit__ = MagicMock(return_value=False)
    if fetch_rows:
        mock_cur.fetchall.return_value = fetch_rows
        mock_cur.description = [
            ("id",), ("title",), ("abstract",), ("pdf_local_path",),
            ("is_arabic_focused",), ("source",), ("primary_topic",), ("publication_year",),
        ]
    # CRITIQUE: psycopg2.extras.execute_values accède à cur.connection.encoding
    mock_cur.connection = MagicMock()
    mock_cur.connection.encoding = "utf-8"
    return mock_cur


def _mock_time_monotonic(start=100.0, step=0.1):
    """Factory pour mock time.monotonic avec valeurs incrémentales"""
    current = [start]
    def _monotonic():
        val = current[0]
        current[0] += step
        return val
    return _monotonic


# =============================================================================
# Tests — process_article (orchestration principale)
# =============================================================================

class TestProcessArticle:
    """Tests du pipeline principal — mock des écritures DB pour éviter FK"""
    
    def test_process_article_returns_dict_on_success(self, agent1_config, fake_article):
        eng = _make_extractor(agent1_config)
        
        with patch.object(eng.ner, "extract", return_value=MagicMock(entities=[])), \
             patch.object(eng.rel_extractor, "extract", return_value=[]), \
             patch.object(eng.pdf_parser, "parse", return_value=MagicMock(success=False, text=None)), \
             patch.object(eng.disambiguator, "normalize_batch", side_effect=lambda x: x), \
             patch.object(eng, "_save_entities", return_value=0), \
             patch.object(eng, "_save_relations", return_value=0), \
             patch.object(eng, "_save_log"), \
             patch.object(eng, "_update_metadata"), \
             patch("time.monotonic", side_effect=_mock_time_monotonic(100.0, 0.1)):
            
            result = eng.process_article(fake_article)
        
        assert isinstance(result, dict)
        assert result["status"] == "success"
        assert result["article_id"] == 1

    def test_process_article_uses_pdf_when_full_depth(self, agent1_config, fake_article_with_pdf):
        eng = _make_extractor(agent1_config)
        
        mock_pdf_result = MagicMock()
        mock_pdf_result.success = True
        mock_pdf_result.text = "PDF content" * 100
        mock_pdf_result.strategy = MagicMock(value="native")
        
        with patch.object(eng.ner, "extract", return_value=MagicMock(entities=[])), \
             patch.object(eng.rel_extractor, "extract", return_value=[]), \
             patch.object(eng.pdf_parser, "parse", return_value=mock_pdf_result), \
             patch.object(eng.disambiguator, "normalize_batch", side_effect=lambda x: x), \
             patch.object(eng, "_save_entities", return_value=0), \
             patch.object(eng, "_save_relations", return_value=0), \
             patch.object(eng, "_save_log"), \
             patch.object(eng, "_update_metadata"), \
             patch("time.monotonic", side_effect=_mock_time_monotonic(100.0, 0.1)):
            
            result = eng.process_article(fake_article_with_pdf)
        
        eng.pdf_parser.parse.assert_called_once()
        assert result["status"] == "success"

    def test_process_article_handles_missing_pdf_gracefully(self, agent1_config, fake_article):
        fake_article["pdf_local_path"] = None
        eng = _make_extractor(agent1_config)
        
        with patch.object(eng.ner, "extract", return_value=MagicMock(entities=[])), \
             patch.object(eng.rel_extractor, "extract", return_value=[]), \
             patch.object(eng.disambiguator, "normalize_batch", side_effect=lambda x: x), \
             patch.object(eng, "_save_entities", return_value=0), \
             patch.object(eng, "_save_relations", return_value=0), \
             patch.object(eng, "_save_log"), \
             patch.object(eng, "_update_metadata"), \
             patch("time.monotonic", side_effect=_mock_time_monotonic(100.0, 0.1)):
            
            result = eng.process_article(fake_article)
        
        assert result["status"] == "success"

    def test_process_article_logs_failure_on_exception(self, agent1_config, fake_article):
        eng = _make_extractor(agent1_config)
        eng.ner.extract.side_effect = RuntimeError("NER crash")
        
        with patch("time.monotonic", side_effect=_mock_time_monotonic(100.0, 0.1)), \
             patch("agents.agent1_extraction.entity_extraction.get_cursor") as mock_get_cur:
            mock_cur = _make_mock_cursor()
            mock_get_cur.return_value = mock_cur
            
            result = eng.process_article(fake_article)
        
        assert result["status"] == "failed"
        assert "error" in result

    def test_process_article_depth_fallback_to_abstract(self, agent1_config, fake_article):
        fake_article["pdf_local_path"] = None
        eng = _make_extractor(agent1_config)
        
        with patch.object(eng.ner, "extract", return_value=MagicMock(entities=[])), \
             patch.object(eng.rel_extractor, "extract", return_value=[]), \
             patch.object(eng.disambiguator, "normalize_batch", side_effect=lambda x: x), \
             patch.object(eng, "_save_entities", return_value=0), \
             patch.object(eng, "_save_relations", return_value=0), \
             patch.object(eng, "_save_log"), \
             patch.object(eng, "_update_metadata"), \
             patch("time.monotonic", side_effect=_mock_time_monotonic(100.0, 0.1)):
            
            result = eng.process_article(fake_article)
        
        assert result["status"] == "success"
        assert result["depth"] == "abstract"  # fallback


# =============================================================================
# Tests — écriture DB
# =============================================================================

class TestDatabaseWrite:
    
    def test_save_entities_calls_execute_values(self, agent1_config):
        eng = _make_extractor(agent1_config)
        
        with patch("agents.agent1_extraction.entity_extraction.get_cursor") as mock_get_cur, \
             patch("agents.agent1_extraction.entity_extraction.psycopg2.extras.execute_values") as mock_exec:
            mock_cur = _make_mock_cursor()
            mock_get_cur.return_value = mock_cur
            
            # Entités sans article_id dans le constructeur (passé séparément)
            from agents.agent1_extraction.ner_pipeline import EntitySpan
            entities = [EntitySpan(
                text="QCRI", normalized_text="Qatar Computing Research Institute",
                entity_type="ORG", source_field="abstract",
                start_char=10, end_char=14, confidence=0.95,
                model_used="spacy", language="en"
            )]
            
            eng._save_entities(1, entities, mock_cur)
            mock_exec.assert_called_once()

    def test_save_entities_empty_list_skips_insert(self, agent1_config):
        eng = _make_extractor(agent1_config)
        
        with patch("agents.agent1_extraction.entity_extraction.get_cursor") as mock_get_cur, \
             patch("agents.agent1_extraction.entity_extraction.psycopg2.extras.execute_values") as mock_exec:
            mock_cur = _make_mock_cursor()
            mock_get_cur.return_value = mock_cur
            
            eng._save_entities(1, [], mock_cur)
            mock_exec.assert_not_called()

    def test_save_relations_calls_execute_values(self, agent1_config):
        eng = _make_extractor(agent1_config)
        
        with patch("agents.agent1_extraction.entity_extraction.get_cursor") as mock_get_cur, \
             patch("agents.agent1_extraction.entity_extraction.psycopg2.extras.execute_values") as mock_exec:
            mock_cur = _make_mock_cursor()
            mock_get_cur.return_value = mock_cur
            
            from agents.agent1_extraction.relation_extractor import RelationSpan
            relations = [RelationSpan(
                source_text="AraBERT", target_text="Arabic NLP",
                relation_type="USED_FOR", confidence=0.88, source_field="abstract"
            )]
            
            eng._save_relations(1, relations, mock_cur)
            mock_exec.assert_called_once()


# =============================================================================
# Tests — méthode run()
# =============================================================================

class TestRunMethod:
    
    def _sample_articles(self, n=3):
        return [{
            "id": i, "title": f"Article {i}", "abstract": "Abstract " * 20,
            "pdf_local_path": None, "is_arabic_focused": i % 2 == 0,
            "source": "arXiv", "primary_topic": "NLP",
            "publication_year": 2020 + (i % 5),
        } for i in range(n)]

    def test_run_returns_report_dict(self, agent1_config):
        eng = _make_extractor(agent1_config)
        
        with patch.object(eng, "_fetch_articles", return_value=self._sample_articles(3)), \
             patch.object(eng, "process_article", return_value={"status": "success", "entities": 5, "relations": 2}), \
             patch("time.monotonic", side_effect=_mock_time_monotonic(100.0, 0.5)):
            
            report = eng.run(only_unprocessed=False)
        
        assert "total" in report and "success" in report and "duration_s" in report

    def test_run_counts_success_and_failure(self, agent1_config):
        eng = _make_extractor(agent1_config)
        
        def mock_process(a):
            return {"status": "success" if a["id"] % 2 == 0 else "failed"}
        
        with patch.object(eng, "_fetch_articles", return_value=self._sample_articles(4)), \
             patch.object(eng, "process_article", side_effect=mock_process), \
             patch("time.monotonic", side_effect=_mock_time_monotonic(100.0, 0.5)):
            
            report = eng.run(only_unprocessed=False)
        
        assert report["success"] == 2 and report["failed"] == 2

    def test_run_with_specific_article_ids(self, agent1_config):
        eng = _make_extractor(agent1_config)
        target_ids = [2, 5, 7]
        
        with patch.object(eng, "_fetch_articles", 
                         return_value=[a for a in self._sample_articles(10) if a["id"] in target_ids]), \
             patch.object(eng, "process_article", return_value={"status": "success"}), \
             patch("time.monotonic", side_effect=_mock_time_monotonic(100.0, 0.3)):
            
            eng.run(article_ids=target_ids, only_unprocessed=False)
        
        assert eng.process_article.call_count == len(target_ids)

    def test_run_fetches_only_unprocessed_by_default(self, agent1_config):
        eng = _make_extractor(agent1_config)
        
        with patch("agents.agent1_extraction.entity_extraction.get_cursor") as mock_get_cur, \
             patch.object(eng, "process_article", return_value={"status": "success"}), \
             patch("time.monotonic", side_effect=_mock_time_monotonic(100.0, 0.2)):
            
            mock_cur = _make_mock_cursor(fetch_rows=self._sample_articles(2))
            mock_get_cur.return_value = mock_cur
            
            eng.run()
            
            sql = str(mock_cur.execute.call_args[0][0]).lower()
            assert "extraction_logs" in sql and "el.article_id is null" in sql


# =============================================================================
# Tests utilitaires
# =============================================================================

class TestUtilities:
    
    def test_determine_depth_full_with_pdf(self, agent1_config, fake_article_with_pdf):
        eng = _make_extractor(agent1_config)
        assert eng._determine_depth(fake_article_with_pdf) == "full"

    def test_determine_depth_fallback_to_abstract(self, agent1_config, fake_article):
        eng = _make_extractor(agent1_config)
        fake_article["pdf_local_path"] = None
        assert eng._determine_depth(fake_article) == "abstract"

    def test_determine_depth_metadata_only(self, agent1_config):
        eng = _make_extractor(agent1_config)
        minimal = {"id": 1, "title": "T", "abstract": "", "pdf_local_path": None}
        assert eng._determine_depth(minimal) == "metadata"