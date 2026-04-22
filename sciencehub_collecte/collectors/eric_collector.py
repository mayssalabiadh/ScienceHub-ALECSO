"""Collecteur ERIC - VERSION ENRICHIE avec focus monde arabe"""

import requests
import logging
from .base_collector import BaseCollector
from config import ERIC_CONFIG

logger = logging.getLogger(__name__)


class EricCollector(BaseCollector):
    def __init__(self, database):
        super().__init__('ERIC', 'education', database)
        self.config = ERIC_CONFIG

    def collect(self, from_date, max_results=1000):
        """
        Collecte ENRICHIE :
        1. Mots-clés généraux éducation (existant)
        2. Mots-clés arabes ciblés (NOUVEAU - config arabic_keywords)
        """

        year = from_date.split('-')[0]

        # ── Étape 1 : Mots-clés généraux (existant) ───────────────────
        general_kws   = self.config.get('keywords', [])[:3]
        max_general   = max_results // 2
        max_per_kw    = max(50, max_general // len(general_kws)) if general_kws else 0

        logger.info(f"ERIC: Collecte générale ({len(general_kws)} keywords)")

        for keyword in general_kws:
            if len(self.articles) >= max_results:
                break
            self._collect_by_keyword(keyword, year, max_per_kw)

        # ── Étape 2 : Mots-clés arabes ciblés (NOUVEAU) ───────────────
        arabic_kws    = self.config.get('arabic_keywords', [])
        max_arabic    = max_results // 2
        max_per_arabic = max(50, max_arabic // len(arabic_kws)) if arabic_kws else 0

        logger.info(f"ERIC: Collecte arabe ({len(arabic_kws)} keywords arabes)")

        for keyword in arabic_kws:
            if len(self.articles) >= max_results:
                break
            self._collect_by_keyword(keyword, year, max_per_arabic)

        logger.info(f"ERIC: Total {len(self.articles)} articles collectés")
        return len(self.articles)

    # ─────────────────────────────────────────────────────────────────
    # COLLECTE PAR MOT-CLÉ (commun général + arabe)
    # ─────────────────────────────────────────────────────────────────

    def _collect_by_keyword(self, keyword, year, max_results):
        """Collecte ERIC pour un mot-clé (général ou arabe)"""
        params = {
            'search':      keyword,
            'pubyearmin':  year,
            'rows':        min(200, max_results),
            'format':      'json'
        }
        try:
            r = requests.get(
                self.config['base_url'],
                params=params,
                timeout=self.config.get('timeout', 30)
            )
            r.raise_for_status()
            docs = r.json().get('response', {}).get('docs', [])

            collected = 0
            for doc in docs:
                if collected >= max_results:
                    break

                unique_id = doc.get('ericid') or doc.get('url') or doc.get('title', '')

                self.articles.append({
                    'id':       unique_id,
                    'title':    doc.get('title', ''),
                    'authors':  ' | '.join(doc.get('author', [])) if isinstance(doc.get('author'), list) else '',
                    'abstract': doc.get('description', ''),
                    'date':     str(doc.get('publicationdateyear', '')),
                    'url':      f"https://eric.ed.gov/?id={doc.get('ericid', '')}" if doc.get('ericid') else doc.get('url', ''),
                    'doi':      '',
                    'keywords': keyword,
                    'citations': 0
                })
                collected += 1

            if collected > 0:
                logger.info(f"ERIC '{keyword}': {collected} articles")

        except requests.RequestException as e:
            logger.error(f"ERIC requête échouée ({keyword}): {e}")