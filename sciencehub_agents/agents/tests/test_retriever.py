"""
Tests unitaires — ArticleRetriever
ScienceHub ALECSO — Agent 4

Stratégie : mock complet de psycopg2 → aucune connexion DB réelle.
Fix v2 : test_fallback_stats mocke _get_conn directement (pas getconn)
         car conn = self._get_conn() est hors du try/except dans corpus_stats().
"""
import os
import pytest
import pandas as pd
from unittest.mock import patch, MagicMock


# ================================================================== #
#  Helper — Mock pool PostgreSQL                                       #
# ================================================================== #
def _make_mock_pool(rows=None):
    rows = rows or []

    mock_cursor = MagicMock()
    mock_cursor.__enter__ = lambda s: mock_cursor
    mock_cursor.__exit__  = MagicMock(return_value=False)
    mock_cursor.fetchall.return_value = rows
    mock_cursor.fetchone.return_value = rows[0] if rows else None

    mock_conn = MagicMock()
    mock_conn.closed = False
    mock_conn.cursor.return_value = mock_cursor

    mock_pool = MagicMock()
    mock_pool.closed = False
    mock_pool.getconn.return_value = mock_conn
    mock_pool.putconn.return_value = None

    return mock_pool, mock_conn, mock_cursor


# ================================================================== #
#  Initialisation                                                      #
# ================================================================== #
class TestArticleRetrieverInit:

    def test_init_reads_top_k_from_config(self, agent4_config):
        with patch("agents.agent4_chatbot.retriever._get_pool"):
            from agents.agent4_chatbot.retriever import ArticleRetriever
            r = ArticleRetriever(config=agent4_config)
        assert r.top_k == 5

    def test_init_embeddings_disabled(self, agent4_config):
        with patch("agents.agent4_chatbot.retriever._get_pool"):
            from agents.agent4_chatbot.retriever import ArticleRetriever
            r = ArticleRetriever(config=agent4_config)
        assert r._emb_enabled is False

    def test_init_keywords_loaded(self, agent4_config):
        with patch("agents.agent4_chatbot.retriever._get_pool"):
            from agents.agent4_chatbot.retriever import ArticleRetriever
            r = ArticleRetriever(config=agent4_config)
        assert "tendance" in r._kw_trend
        assert "arabe"    in r._kw_compare

    def test_fallback_stats_from_yaml(self, agent4_config):
        """
        corpus_stats() retourne les valeurs YAML quand DB inaccessible.
        On mocke _get_conn() directement car l'appel est hors du try/except.
        """
        with patch("agents.agent4_chatbot.retriever._get_pool"):
            from agents.agent4_chatbot.retriever import ArticleRetriever
            r = ArticleRetriever(config=agent4_config)

        # Mocker _get_conn pour lever une exception → fallback déclenché
        with patch.object(r, "_get_conn", side_effect=Exception("DB down")):
            stats = r.corpus_stats()

        assert stats["total"]    == 13816
        assert stats["arabic"]   == 3487
        assert stats["year_min"] == 2016
        assert stats["year_max"] == 2026


# ================================================================== #
#  Recherche full-text                                                 #
# ================================================================== #
class TestSearchFulltext:

    def test_search_returns_articles(self, agent4_config, fake_article):
        mock_pool, _, mock_cursor = _make_mock_pool(rows=[fake_article])
        mock_cursor.fetchall.return_value = [fake_article]

        with patch("agents.agent4_chatbot.retriever._get_pool", return_value=mock_pool):
            from agents.agent4_chatbot.retriever import ArticleRetriever
            r = ArticleRetriever(config=agent4_config)
            results = r._search_fulltext("Arabic NLP")

        assert len(results) == 1
        assert results[0]["title"] == fake_article["title"]

    def test_search_empty_query_returns_list(self, agent4_config):
        mock_pool, _, mock_cursor = _make_mock_pool(rows=[])
        mock_cursor.fetchall.return_value = []

        with patch("agents.agent4_chatbot.retriever._get_pool", return_value=mock_pool):
            from agents.agent4_chatbot.retriever import ArticleRetriever
            r = ArticleRetriever(config=agent4_config)
            results = r._search_fulltext("")

        assert results == []

    def test_search_with_pillar_filter(self, agent4_config, fake_article):
        mock_pool, _, mock_cursor = _make_mock_pool(rows=[fake_article])
        mock_cursor.fetchall.return_value = [fake_article]

        with patch("agents.agent4_chatbot.retriever._get_pool", return_value=mock_pool):
            from agents.agent4_chatbot.retriever import ArticleRetriever
            r = ArticleRetriever(config=agent4_config)
            results = r._search_fulltext("NLP", filters={"pillar": "Sciences"})

        assert isinstance(results, list)

    def test_search_db_error_returns_empty(self, agent4_config):
        """Erreur DB dans search() → retourne [] sans lever d'exception."""
        mock_pool, mock_conn, _ = _make_mock_pool()
        mock_conn.cursor.side_effect = Exception("Connection lost")

        with patch("agents.agent4_chatbot.retriever._get_pool", return_value=mock_pool):
            from agents.agent4_chatbot.retriever import ArticleRetriever
            r = ArticleRetriever(config=agent4_config)
            results = r._search_fulltext("NLP")

        assert results == []


# ================================================================== #
#  Fallback embeddings                                                 #
# ================================================================== #
class TestSearchFallback:

    def test_search_calls_embeddings_when_fulltext_empty(self, agent4_config):
        """Full-text retourne [] + embeddings activés → search_embeddings appelé."""
        config = {**agent4_config, "embeddings": {
            **agent4_config["embeddings"], "enabled": True
        }}
        mock_pool, _, mock_cursor = _make_mock_pool(rows=[])
        mock_cursor.fetchall.return_value = []

        with patch("agents.agent4_chatbot.retriever._get_pool", return_value=mock_pool):
            from agents.agent4_chatbot.retriever import ArticleRetriever
            r = ArticleRetriever(config=config)

            with patch.object(r, "search_embeddings", return_value=[{"id": 99}]) as mock_emb:
                results = r.search("requête sans résultat lexical")

            mock_emb.assert_called_once()
            assert results == [{"id": 99}]

    def test_search_does_not_call_embeddings_when_fulltext_has_results(
        self, agent4_config, fake_article
    ):
        """Full-text retourne résultats → search_embeddings jamais appelé."""
        config = {**agent4_config, "embeddings": {
            **agent4_config["embeddings"], "enabled": True
        }}
        mock_pool, _, mock_cursor = _make_mock_pool(rows=[fake_article])
        mock_cursor.fetchall.return_value = [fake_article]

        with patch("agents.agent4_chatbot.retriever._get_pool", return_value=mock_pool):
            from agents.agent4_chatbot.retriever import ArticleRetriever
            r = ArticleRetriever(config=config)

            with patch.object(r, "search_embeddings") as mock_emb:
                r.search("Arabic NLP")

            mock_emb.assert_not_called()

    def test_search_embeddings_disabled_no_fallback(self, agent4_config):
        """Embeddings désactivés → search_embeddings jamais appelé."""
        mock_pool, _, mock_cursor = _make_mock_pool(rows=[])
        mock_cursor.fetchall.return_value = []

        with patch("agents.agent4_chatbot.retriever._get_pool", return_value=mock_pool):
            from agents.agent4_chatbot.retriever import ArticleRetriever
            r = ArticleRetriever(config=agent4_config)

            with patch.object(r, "search_embeddings") as mock_emb:
                results = r.search("no results query")

            mock_emb.assert_not_called()
            assert results == []


# ================================================================== #
#  Contexte statistique Agent 2                                        #
# ================================================================== #
class TestStatsContext:

    def test_missing_agent2_dir_returns_empty(self, agent4_config, tmp_path):
        config = {**agent4_config, "outputs": {"agent2_path": str(tmp_path / "inexistant")}}

        with patch("agents.agent4_chatbot.retriever._get_pool"):
            from agents.agent4_chatbot.retriever import ArticleRetriever
            r = ArticleRetriever(config=config)
            ctx = r.get_stats_context("some query")

        assert ctx == {}

    def test_descriptive_stats_loaded(self, agent4_config, tmp_path):
        csv_path = tmp_path / "descriptive_stats.csv"
        pd.DataFrame({"pillar": ["Sciences", "Education"], "count": [100, 50]}).to_csv(
            csv_path, index=False
        )
        config = {**agent4_config, "outputs": {"agent2_path": str(tmp_path)}}

        with patch("agents.agent4_chatbot.retriever._get_pool"):
            from agents.agent4_chatbot.retriever import ArticleRetriever
            r = ArticleRetriever(config=config)
            ctx = r.get_stats_context("general query")

        assert "descriptive_stats" in ctx
        assert len(ctx["descriptive_stats"]) == 2

    def test_temporal_trends_loaded_on_keyword(self, agent4_config, tmp_path):
        (tmp_path / "descriptive_stats.csv").write_text("pillar,count\nSciences,100\n")
        pd.DataFrame({"publication_year": [2020, 2021], "count": [300, 400]}).to_csv(
            tmp_path / "temporal_trends.csv", index=False
        )
        config = {**agent4_config, "outputs": {"agent2_path": str(tmp_path)}}

        with patch("agents.agent4_chatbot.retriever._get_pool"):
            from agents.agent4_chatbot.retriever import ArticleRetriever
            r = ArticleRetriever(config=config)

            ctx_with    = r.get_stats_context("quelle est l'évolution des publications ?")
            ctx_without = r.get_stats_context("tell me about institutions")

        assert "temporal_trends"     in ctx_with
        assert "temporal_trends" not in ctx_without


# ================================================================== #
#  Pipeline enrichi complet                                            #
# ================================================================== #
class TestGetSourcesEnriched:

    def test_returns_required_keys(self, agent4_config, fake_article):
        mock_pool, _, mock_cursor = _make_mock_pool(rows=[fake_article])
        mock_cursor.fetchall.return_value = [fake_article]

        with patch("agents.agent4_chatbot.retriever._get_pool", return_value=mock_pool):
            from agents.agent4_chatbot.retriever import ArticleRetriever
            r = ArticleRetriever(config=agent4_config)

            with patch.object(r, "search_entities", return_value=[]):
                with patch.object(r, "get_stats_context", return_value={}):
                    result = r.get_sources_enriched("Arabic NLP")

        assert "articles"  in result
        assert "entities"  in result
        assert "relations" in result
        assert "stats_ctx" in result

    def test_relation_search_triggered_by_keyword(self, agent4_config):
        mock_pool, _, mock_cursor = _make_mock_pool(rows=[])
        mock_cursor.fetchall.return_value = []

        with patch("agents.agent4_chatbot.retriever._get_pool", return_value=mock_pool):
            from agents.agent4_chatbot.retriever import ArticleRetriever
            r = ArticleRetriever(config=agent4_config)

            with patch.object(r, "search_relations", return_value=[]) as mock_rel, \
                 patch.object(r, "search_entities",  return_value=[]), \
                 patch.object(r, "get_stats_context", return_value={}):
                r.get_sources_enriched("collaboration entre institutions Gulf")

            mock_rel.assert_called_once()

    def test_relation_search_not_triggered_without_keyword(self, agent4_config):
        mock_pool, _, mock_cursor = _make_mock_pool(rows=[])
        mock_cursor.fetchall.return_value = []

        with patch("agents.agent4_chatbot.retriever._get_pool", return_value=mock_pool):
            from agents.agent4_chatbot.retriever import ArticleRetriever
            r = ArticleRetriever(config=agent4_config)

            with patch.object(r, "search_relations", return_value=[]) as mock_rel, \
                 patch.object(r, "search_entities",  return_value=[]), \
                 patch.object(r, "get_stats_context", return_value={}):
                r.get_sources_enriched("Arabic NLP publications")

            mock_rel.assert_not_called()