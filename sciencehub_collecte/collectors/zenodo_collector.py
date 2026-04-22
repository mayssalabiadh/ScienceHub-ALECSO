"""Collecteur Zenodo - VERSION ENRICHIE avec focus monde arabe"""

import requests
import time
import logging
from .base_collector import BaseCollector
from config import ZENODO_CONFIG
from datetime import datetime

logger = logging.getLogger(__name__)


class ZenodoCollector(BaseCollector):
    """Collecteur Zenodo — culture générale + patrimoine arabe"""

    def __init__(self, database):
        super().__init__('Zenodo', 'culture', database)
        self.base_url = "https://zenodo.org/api/records"
        self.per_page = 25      # Max sans authentification
        self.timeout  = 30

        # Concepts généraux (existant)
        self.general_concepts = [
            'cultural heritage', 'linguistics', 'literature',
            'humanities', 'anthropology', 'history',
            'philosophy', 'Arabic language', 'Islamic studies'
        ]

    def collect(self, from_date, max_results=1000):
        """
        Collecte ENRICHIE :
        1. Concepts culture généraux (existant)
        2. Requêtes arabes ciblées (NOUVEAU - config arabic_queries)
        """

        from_dt = datetime.strptime(from_date, "%Y-%m-%d")

        # ── Étape 1 : Concepts généraux ───────────────────────────────
        max_general     = max_results // 2
        max_per_concept = max(30, max_general // len(self.general_concepts))

        logger.info(f"Zenodo: Collecte générale ({len(self.general_concepts)} concepts)")

        for concept in self.general_concepts:
            if len(self.articles) >= max_results:
                break
            self._collect_by_query(concept, from_dt, max_per_concept)
            time.sleep(2)

        # ── Étape 2 : Requêtes arabes ciblées (NOUVEAU) ───────────────
        arabic_queries  = ZENODO_CONFIG.get('arabic_queries', [])
        max_arabic      = max_results // 2
        max_per_arabic  = max(30, max_arabic // len(arabic_queries)) if arabic_queries else 0

        logger.info(f"Zenodo: Collecte arabe ({len(arabic_queries)} requêtes)")

        for query in arabic_queries:
            if len(self.articles) >= max_results:
                break
            self._collect_by_query(query, from_dt, max_per_arabic)
            time.sleep(2)

        logger.info(f"Zenodo: Total {len(self.articles)} articles collectés")
        return len(self.articles)

    # ─────────────────────────────────────────────────────────────────
    # COLLECTE PAR REQUÊTE (commun général + arabe)
    # ─────────────────────────────────────────────────────────────────

    def _collect_by_query(self, query, from_dt, max_results):
        """Collecte Zenodo pour une requête (générale ou arabe)"""
        page      = 1
        collected = 0

        while collected < max_results:
            try:
                params = {
                    'q':      query,
                    'size':   min(25, max_results - collected),
                    'page':   page,
                    'sort':   'mostrecent',
                    'status': 'published'
                }
                response = requests.get(
                    self.base_url,
                    params=params,
                    timeout=self.timeout,
                    headers={'Accept': 'application/json'}
                )
                response.raise_for_status()

                hits = response.json().get('hits', {}).get('hits', [])
                if not hits:
                    break

                for item in hits:
                    try:
                        metadata    = item.get('metadata', {})
                        pub_date_str = metadata.get('publication_date', '')
                        if not pub_date_str:
                            continue

                        try:
                            pub_dt = datetime.strptime(pub_date_str[:10], "%Y-%m-%d")
                        except ValueError:
                            continue

                        if pub_dt < from_dt:
                            continue

                        creators = metadata.get('creators', [])
                        authors  = ' | '.join([
                            c.get('name', '') for c in creators if c.get('name')
                        ])

                        links    = item.get('links', {})
                        html_url = links.get('self_html', '') or links.get('html', '')

                        self.articles.append({
                            'id':        str(item.get('id', '')),
                            'title':     metadata.get('title', ''),
                            'authors':   authors,
                            'abstract':  metadata.get('description', ''),
                            'date':      pub_date_str,
                            'url':       html_url,
                            'doi':       metadata.get('doi', ''),
                            'keywords':  f"{query} | " + ' | '.join(metadata.get('keywords', [])),
                            'citations': 0,
                        })
                        collected += 1

                    except Exception as e:
                        logger.warning(f"Zenodo parsing error: {e}")
                        continue

                logger.info(f"Zenodo '{query[:40]}' page {page}: {len(hits)} résultats, {collected} collectés")
                page += 1
                time.sleep(1)

            except requests.exceptions.HTTPError as e:
                if e.response.status_code == 429:
                    logger.warning("Zenodo rate limit, pause 60s...")
                    time.sleep(60)
                    continue
                else:
                    logger.error(f"Zenodo HTTP {e.response.status_code}: {e}")
                    break
            except Exception as e:
                logger.error(f"Zenodo query '{query}' page {page}: {e}")
                break

        if collected > 0:
            logger.info(f"Zenodo '{query[:40]}': total = {collected}")
        return collected