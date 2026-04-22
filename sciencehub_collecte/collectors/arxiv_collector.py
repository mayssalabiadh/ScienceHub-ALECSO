"""Collecteur arXiv - VERSION ENRICHIE avec focus monde arabe"""

import arxiv
import time
import logging
from .base_collector import BaseCollector
from config import ARXIV_CONFIG

logger = logging.getLogger(__name__)


class ArxivCollector(BaseCollector):
    def __init__(self, database):
        super().__init__('arXiv', 'sciences', database)
        self.config = ARXIV_CONFIG

    def collect(self, from_date, max_results=1000):
        """
        Collecte ENRICHIE :
        1. Catégories générales cs.AI, cs.CL, etc. (existant)
        2. Requêtes arabes ciblées (NOUVEAU - config arabic_queries)
        """

        # ── Étape 1 : Catégories générales ────────────────────────────
        categories    = list(self.config['categories'].items())[:3]
        max_general   = max_results // 2
        max_per_cat   = max(50, max_general // len(categories))

        logger.info(f"arXiv: Collecte générale ({len(categories)} catégories, ~{max_per_cat}/cat)")

        for cat, name in categories:
            if len(self.articles) >= max_results:
                break
            self._collect_by_category(cat, max_per_cat)
            time.sleep(self.config['delay_seconds'])

        # ── Étape 2 : Requêtes arabes ciblées (NOUVEAU) ───────────────
        arabic_queries = self.config.get('arabic_queries', [])
        max_arabic     = max_results // 2
        max_per_query  = max(30, max_arabic // len(arabic_queries)) if arabic_queries else 0

        logger.info(f"arXiv: Collecte arabe ({len(arabic_queries)} requêtes, ~{max_per_query}/query)")

        for query in arabic_queries:
            if len(self.articles) >= max_results:
                break
            self._collect_by_arabic_query(query, max_per_query)
            time.sleep(self.config['delay_seconds'])

        logger.info(f"arXiv: Total {len(self.articles)} articles collectés")
        return len(self.articles)

    # ─────────────────────────────────────────────────────────────────
    # COLLECTE PAR CATÉGORIE (existant, inchangé)
    # ─────────────────────────────────────────────────────────────────

    def _collect_by_category(self, category, max_results):
        try:
            client = arxiv.Client(
                page_size=100,
                delay_seconds=self.config['delay_seconds']
            )
            search = arxiv.Search(
                query=f"cat:{category}",
                max_results=max_results,
                sort_by=arxiv.SortCriterion.SubmittedDate
            )
            collected = 0
            for result in client.results(search):
                if collected >= max_results:
                    break
                self.articles.append(self._parse_result(result))
                collected += 1
            if collected > 0:
                logger.info(f"arXiv cat:{category}: {collected} articles")
        except Exception as e:
            logger.error(f"arXiv catégorie {category}: {e}")

    # ─────────────────────────────────────────────────────────────────
    # COLLECTE PAR REQUÊTE ARABE (NOUVEAU)
    # ─────────────────────────────────────────────────────────────────

    def _collect_by_arabic_query(self, query, max_results):
        """Collecte ciblée monde arabe par requête textuelle (titre + abstract)"""
        try:
            client = arxiv.Client(
                page_size=100,
                delay_seconds=self.config['delay_seconds']
            )
            search = arxiv.Search(
                query=query,
                max_results=max_results,
                sort_by=arxiv.SortCriterion.Relevance   # Pertinence > date pour arabes
            )
            collected = 0
            for result in client.results(search):
                if collected >= max_results:
                    break
                self.articles.append(self._parse_result(result))
                collected += 1
            if collected > 0:
                logger.info(f"arXiv arabic '{query[:50]}': {collected} articles")
        except Exception as e:
            logger.error(f"arXiv arabic query '{query[:50]}': {e}")

    # ─────────────────────────────────────────────────────────────────
    # PARSING COMMUN
    # ─────────────────────────────────────────────────────────────────

    def _parse_result(self, result):
        return {
            'id':        result.get_short_id(),
            'title':     result.title,
            'authors':   ' | '.join([a.name for a in result.authors[:5]]),
            'abstract':  result.summary[:1000],
            'date':      result.published.strftime('%Y-%m-%d'),
            'url':       result.entry_id,
            'doi':       result.doi or '',
            'pdf_url':   result.pdf_url or '',
            'keywords':  ' | '.join(result.categories),
            'citations': 0
        }