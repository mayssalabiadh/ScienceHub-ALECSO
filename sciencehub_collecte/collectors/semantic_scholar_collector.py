"""Collecteur Semantic Scholar - VERSION ENRICHIE avec focus monde arabe"""

import requests
import time
import logging
from .base_collector import BaseCollector
from config import SEMANTIC_SCHOLAR_CONFIG

logger = logging.getLogger(__name__)


class SemanticScholarCollector(BaseCollector):

    def __init__(self, pillar, database):
        super().__init__('SemanticScholar', pillar, database)
        self.config = SEMANTIC_SCHOLAR_CONFIG

    def collect(self, from_date, max_results=1000):
        """
        Collecte ENRICHIE :
        1. Requêtes générales IA/ML (existant)
        2. Requêtes arabes ciblées (NOUVEAU - config arabic_queries)
        """

        if not from_date:
            logger.warning("from_date manquant pour SemanticScholar")
            return 0

        year = from_date.split('-')[0]

        # ── Étape 1 : Requêtes générales (existant) ───────────────────
        general_queries = self.config.get('queries', [])[:2]
        max_general     = max_results // 2
        max_per_query   = max(50, max_general // len(general_queries)) if general_queries else 0

        logger.info(f"SemanticScholar: Collecte générale ({len(general_queries)} requêtes)")

        for query in general_queries:
            if len(self.articles) >= max_results:
                break
            self._collect_by_query(query, year, max_per_query)
            time.sleep(self.config.get('delay_seconds', 3))

        # ── Étape 2 : Requêtes arabes ciblées (NOUVEAU) ───────────────
        arabic_queries  = self.config.get('arabic_queries', [])
        max_arabic      = max_results // 2
        max_per_arabic  = max(50, max_arabic // len(arabic_queries)) if arabic_queries else 0

        logger.info(f"SemanticScholar: Collecte arabe ({len(arabic_queries)} requêtes)")

        for query in arabic_queries:
            if len(self.articles) >= max_results:
                break
            self._collect_by_query(query, year, max_per_arabic)
            time.sleep(self.config.get('delay_seconds', 3))

        logger.info(f"SemanticScholar: Total {len(self.articles)} articles collectés")
        return len(self.articles)

    # ─────────────────────────────────────────────────────────────────
    # COLLECTE PAR REQUÊTE (commun général + arabe)
    # ─────────────────────────────────────────────────────────────────

    def _collect_by_query(self, query, year, max_results):
        """Collecte pour une requête (générale ou arabe)"""
        params = {
            'query':  query,
            'year':   f'{year}-',
            'limit':  min(100, max_results),
            'fields': 'paperId,title,authors,abstract,year,url,citationCount'
        }
        try:
            response = requests.get(
                f"{self.config['base_url']}/paper/search",
                params=params,
                timeout=self.config.get('timeout', 30)
            )
            response.raise_for_status()
            papers = response.json().get('data', [])

            collected = 0
            for paper in papers:
                if collected >= max_results:
                    break

                paper_id = paper.get('paperId', '')
                if any(a['id'] == paper_id for a in self.articles):
                    continue

                self.articles.append({
                    'id':        paper_id,
                    'title':     paper.get('title', ''),
                    'authors':   ' | '.join([
                                     a.get('name', '')
                                     for a in paper.get('authors', [])[:5]
                                 ]),
                    'abstract':  (paper.get('abstract') or '')[:1000],
                    'date':      str(paper.get('year', '')),
                    'url':       paper.get('url', ''),
                    'doi':       '',
                    'keywords':  query,
                    'citations': paper.get('citationCount', 0)
                })
                collected += 1

            if collected > 0:
                logger.info(f"SemanticScholar '{query[:40]}': {collected} articles")

        except requests.exceptions.RequestException as e:
            logger.error(f"SemanticScholar requête échouée ({query[:40]}): {e}")
        except Exception as e:
            logger.error(f"SemanticScholar erreur inattendue ({query[:40]}): {e}")