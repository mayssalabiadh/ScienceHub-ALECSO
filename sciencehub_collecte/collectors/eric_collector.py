"""Collecteur ERIC - ScienceHub ALECSO"""

import requests
import logging
from .base_collector import BaseCollector
from config.config_collectors import ERIC_CONFIG

logger = logging.getLogger(__name__)


class EricCollector(BaseCollector):
    def __init__(self, database):
        super().__init__('ERIC', 'education', database)
        self.config = ERIC_CONFIG

    def collect(self, from_date, max_results=1000):
        """
        Collecte en deux étapes :
        1. Tous les mots-clés généraux configurés
        2. Mots-clés arabes ciblés
        """

        year = from_date.split('-')[0]

        # ── Étape 1 : Mots-clés généraux ──────────────────────────────
        general_kws = self.config.get('keywords', [])
        max_per_kw  = self.config.get('max_per_keyword', max(50, (max_results // 2) // len(general_kws)) if general_kws else 0)

        logger.info(f"ERIC: Collecte générale ({len(general_kws)} keywords)")

        for keyword in general_kws:
            if len(self.articles) >= max_results:
                break
            self._collect_by_keyword(keyword, year, max_per_kw)

        # ── Étape 2 : Mots-clés arabes ────────────────────────────────
        arabic_kws     = self.config.get('arabic_keywords', [])
        max_per_arabic = self.config.get('max_per_arabic_keyword', max(50, (max_results // 2) // len(arabic_kws)) if arabic_kws else 0)

        logger.info(f"ERIC: Collecte arabe ({len(arabic_kws)} keywords arabes)")

        for keyword in arabic_kws:
            if len(self.articles) >= max_results:
                break
            self._collect_by_keyword(keyword, year, max_per_arabic)

        logger.info(f"ERIC: Total {len(self.articles)} articles collectés")
        return len(self.articles)

    # ─────────────────────────────────────────────────────────────────
    # COLLECTE PAR MOT-CLÉ
    # ─────────────────────────────────────────────────────────────────

    def _collect_by_keyword(self, keyword, year, max_results):
        params = {
            'search':     keyword,
            'pubyearmin': year,
            'rows':       min(200, max_results),
            'format':     'json'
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
                pub_year = doc.get('publicationdateyear')
                if pub_year and isinstance(pub_year, int) and 2010 <= pub_year <= 2026:
                    date_str = str(pub_year)
                else:
                    date_str = ''

                added = self._add_article({
                    'id':        unique_id,
                    'title':     doc.get('title', ''),
                    'authors':   ' | '.join(doc.get('author', [])) if isinstance(doc.get('author'), list) else '',
                    'abstract':  doc.get('description', ''),
                    'date':      date_str,
                    'url':       f"https://eric.ed.gov/?id={doc.get('ericid', '')}" if doc.get('ericid') else doc.get('url', ''),
                    'doi':       '',
                    'keywords':  keyword,
                    'citations': 0
                })
                if added:
                    collected += 1

            if collected > 0:
                logger.info(f"ERIC '{keyword}': {collected} articles")

        except requests.RequestException as e:
            logger.error(f"ERIC requête échouée ({keyword}): {e}")