"""Collecteur OpenAlex - VERSION ENRICHIE avec focus monde arabe"""

import requests
import time
import logging
from .base_collector import BaseCollector
from config import OPENALEX_CONFIG

logger = logging.getLogger(__name__)


class OpenAlexCollector(BaseCollector):
    """Collecteur OpenAlex - concepts généraux + recherches arabes ciblées"""

    def __init__(self, pillar, database):
        super().__init__('OpenAlex', pillar, database)
        self.config = OPENALEX_CONFIG
        self.headers = {
            "User-Agent": f"ScienceHub ALECSO ({self.config['email']})"
        }

    def collect(self, from_date, max_results=1000):
        """
        Collecte ENRICHIE :
        1. Concepts généraux par pilier (existant)
        2. Requêtes textuelles arabes ciblées (NOUVEAU)
        """

        pillar_concepts = {
            'sciences':  ['C154945302', 'C119857082', 'C41008148', 'C86803240'],
            'education': ['C41895202', 'C134018914', 'C134560507'],
            'culture':   ['C138885662', 'C162324750', 'C15744967', 'C127413603']
        }
        concepts = pillar_concepts.get(self.pillar, [])

        # ── Étape 1 : Collecte générale par concepts ──────────────────
        max_general     = max_results // 2
        max_per_concept = max(50, max_general // len(concepts)) if concepts else 0

        logger.info(f"OpenAlex ({self.pillar}): Collecte générale ({len(concepts)} concepts)")

        for concept_id in concepts:
            if len(self.articles) >= max_results:
                break
            self._collect_by_concept(concept_id, from_date, max_per_concept)
            time.sleep(1)

        # ── Étape 2 : Requêtes arabes ciblées (NOUVEAU) ───────────────
        all_arabic_queries = self.config.get('arabic_queries', [])

        # Filtrer selon le pilier courant
        arabic_queries = self._filter_arabic_queries_by_pillar(all_arabic_queries)

        max_arabic    = max_results // 2
        max_per_query = max(50, max_arabic // len(arabic_queries)) if arabic_queries else 0

        logger.info(f"OpenAlex ({self.pillar}): Collecte arabe ({len(arabic_queries)} requêtes)")

        for query in arabic_queries:
            if len(self.articles) >= max_results:
                break
            self._collect_by_search(query, from_date, max_per_query)
            time.sleep(1)

        logger.info(f"OpenAlex ({self.pillar}): Total {len(self.articles)} articles collectés")
        return len(self.articles)

    # ─────────────────────────────────────────────────────────────────
    # FILTRE QUERIES PAR PILIER
    # ─────────────────────────────────────────────────────────────────

    def _filter_arabic_queries_by_pillar(self, queries):
        """Sélectionne les requêtes arabes pertinentes pour ce pilier"""

        sciences_kws  = ['arabic nlp', 'arabic natural', 'arabic machine', 'arabic sentiment',
                         'arabic speech', 'arabic text', 'arabic named', 'arabic language model',
                         'arabert', 'arabic bert', 'arabic question', 'arabic information',
                         'dialectal', 'levantine', 'egyptian arabic', 'maghrebi', 'gulf arabic']

        education_kws = ['arabic education', 'e-learning arab', 'higher education arab',
                         'arabic language teach', 'education policy arab',
                         'stem education middle east']

        culture_kws   = ['arabic cultural', 'arab digital', 'arabic literature',
                         'islamic heritage', 'arabic manuscripts', 'arab world knowledge']

        kws_map = {
            'sciences':  sciences_kws,
            'education': education_kws,
            'culture':   culture_kws,
        }
        pillar_kws = kws_map.get(self.pillar, [])

        return [q for q in queries if any(kw in q.lower() for kw in pillar_kws)]

    # ─────────────────────────────────────────────────────────────────
    # COLLECTE PAR CONCEPT (existant, inchangé)
    # ─────────────────────────────────────────────────────────────────

    def _collect_by_concept(self, concept_id, from_date, max_results):
        page      = 1
        collected = 0

        while collected < max_results:
            try:
                params = {
                    'filter':   f'concepts.id:{concept_id},from_publication_date:{from_date}',
                    'per-page': min(self.config['per_page'], max_results - collected),
                    'page':     page
                }
                response = requests.get(
                    self.config['base_url'],
                    params=params,
                    headers=self.headers,
                    timeout=self.config['timeout']
                )
                response.raise_for_status()

                results = response.json().get('results', [])
                if not results:
                    break

                for work in results:
                    self.articles.append(self._parse_work(work))
                    collected += 1

                page += 1
                if page * self.config['per_page'] >= 10000:
                    break

            except Exception as e:
                logger.error(f"OpenAlex concept {concept_id}: {e}")
                break

    # ─────────────────────────────────────────────────────────────────
    # COLLECTE PAR RECHERCHE TEXTUELLE (NOUVEAU - monde arabe)
    # ─────────────────────────────────────────────────────────────────

    def _collect_by_search(self, query, from_date, max_results):
        """Collecte via recherche texte libre — utilisée pour les requêtes arabes"""
        page      = 1
        collected = 0

        while collected < max_results:
            try:
                params = {
                    'search':   query,
                    'filter':   f'from_publication_date:{from_date}',
                    'per-page': min(self.config['per_page'], max_results - collected),
                    'page':     page
                }
                response = requests.get(
                    self.config['base_url'],
                    params=params,
                    headers=self.headers,
                    timeout=self.config['timeout']
                )
                response.raise_for_status()

                results = response.json().get('results', [])
                if not results:
                    break

                for work in results:
                    self.articles.append(self._parse_work(work))
                    collected += 1

                page += 1
                if page * self.config['per_page'] >= 5000:
                    break

            except Exception as e:
                logger.error(f"OpenAlex search '{query}': {e}")
                break

        if collected > 0:
            logger.info(f"OpenAlex search '{query[:50]}': {collected} articles")

    # ─────────────────────────────────────────────────────────────────
    # PARSING COMMUN
    # ─────────────────────────────────────────────────────────────────

    def _parse_work(self, work):
        return {
            'id':        work.get('id', '').replace('https://openalex.org/', ''),
            'title':     work.get('title', ''),
            'authors':   ' | '.join([
                             a.get('author', {}).get('display_name', '')
                             for a in work.get('authorships', [])[:5]
                         ]),
            'abstract':  self._rebuild_abstract(work.get('abstract_inverted_index'))[:1000],
            'date':      work.get('publication_date', ''),
            'url':       work.get('id', ''),
            'doi':       work.get('doi', ''),
            'keywords':  ' | '.join([
                             c.get('display_name', '')
                             for c in work.get('concepts', [])[:5]
                         ]),
            'citations': work.get('cited_by_count', 0)
        }

    def _rebuild_abstract(self, inverted_index):
        """Reconstruit l'abstract depuis abstract_inverted_index OpenAlex"""
        if not inverted_index:
            return ""
        word_positions = [
            (pos, word)
            for word, positions in inverted_index.items()
            for pos in positions
        ]
        word_positions.sort()
        return " ".join(word for _, word in word_positions)