"""Collecteur OpenAlex - ScienceHub ALECSO """

import requests
import time
import logging
from .base_collector import BaseCollector
from config.config_collectors import OPENALEX_CONFIG

logger = logging.getLogger(__name__)


# Mapping concept_id → pilier(s) — dérivé des clés du config
CONCEPT_PILLAR_MAP = {
    # Sciences
    'C154945302': ['sciences'],          # Artificial Intelligence
    'C119857082': ['sciences'],          # Machine Learning
    'C41008148':  ['sciences'],          # Computer Science
    'C86803240':  ['sciences'],          # Biology
    'C71924100':  ['sciences'],          # Medicine
    'C204321447': ['sciences'],          # Natural Language Processing
    'C11661580':  ['sciences'],          # Speech Recognition
    'C70721514':  ['sciences'],          # Machine Translation
    # Education
    'C41895202':  ['education'],         # Education
    'C134018914': ['education'],         # Higher Education
    'C134560507': ['education'],         # Educational Technology
    # Culture
    'C138885662': ['culture'],           # Philosophy
    'C162324750': ['culture'],           # History
    'C15744967':  ['culture'],           # Linguistics
    'C127413603': ['culture'],           # Literature
    'C205649164': ['culture'],           # Anthropology
}


class OpenAlexCollector(BaseCollector):
    """Collecteur OpenAlex - concepts généraux + recherches arabes ciblées"""

    def __init__(self, pillar, database):
        super().__init__('OpenAlex', pillar, database)
        self.config = OPENALEX_CONFIG

        self.headers = {
            "User-Agent": f"ScienceHub ALECSO ({self.config['email']})",
            "Accept": "application/json"
        }

    def collect(self, from_date, max_results=1000):
        """
        Collecte ENRICHIE :
        1. Concepts du config filtrés par pilier
        2. Requêtes textuelles arabes ciblées
        """

        # FIX: concepts lus depuis le config et filtrés par pilier via CONCEPT_PILLAR_MAP
        all_concept_ids = list(self.config.get('concepts', {}).keys())
        concepts = [
            cid for cid in all_concept_ids
            if self.pillar in CONCEPT_PILLAR_MAP.get(cid, [])
        ]

        # ── Étape 1 : Collecte générale par concepts ──────────────────
        max_general     = max_results // 2
        max_per_concept = max(50, max_general // len(concepts)) if concepts else 0

        logger.info(f"OpenAlex ({self.pillar}): Collecte générale ({len(concepts)} concepts)")

        for concept_id in concepts:
            if len(self.articles) >= max_results:
                break
            self._collect_by_concept(concept_id, from_date, max_per_concept)
            time.sleep(1)

        # ── Étape 2 : Requêtes arabes ciblées ─────────────────────────
        all_arabic_queries = self.config.get('arabic_queries', [])
        arabic_queries     = self._filter_arabic_queries_by_pillar(all_arabic_queries)

        # FIX: max_per_arabic_query lu depuis le config
        max_per_query = self.config.get(
            'max_per_arabic_query',
            max(50, (max_results // 2) // len(arabic_queries)) if arabic_queries else 0
        )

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

        pillar_keywords = {
            'sciences': [
                'arabic nlp', 'arabic natural language', 'arabic machine translation',
                'arabic sentiment analysis', 'arabic speech recognition', 'arabic text classification',
                'arabic named entity', 'arabic language model', 'arabert', 'arabic bert',
                'arabic question answering', 'arabic information extraction',
                'dialectal arabic', 'levantine arabic', 'egyptian arabic',
                'maghrebi arabic', 'gulf arabic'
            ],
            'education': [
                'arabic education', 'e-learning arabic', 'higher education arab',
                'arabic language teaching', 'education policy arab',
                'stem education middle east'
            ],
            'culture': [
                'arabic cultural heritage', 'arab digital humanities', 'arabic literature',
                'islamic heritage', 'arabic manuscripts', 'arab world knowledge'
            ]
        }

        pillar_kws = pillar_keywords.get(self.pillar, [])

        if not pillar_kws:
            logger.warning(f"⚠️  Aucun mot-clé défini pour le pilier '{self.pillar}'")
            return []

        def _query_matches_pillar(query: str, keywords: list) -> bool:
            if not query:
                return False
            query_lower = query.lower().strip()
            for kw in keywords:
                kw_lower = kw.lower().strip()
                if not kw_lower:
                    continue
                if kw_lower in query_lower:
                    return True
                kw_words = [w for w in kw_lower.split() if len(w) > 2]
                if kw_words and all(w in query_lower for w in kw_words):
                    return True
            return False

        filtered = [q for q in queries if _query_matches_pillar(q, pillar_kws)]

        if logger.isEnabledFor(logging.DEBUG):
            logger.debug(f"🔍 Filtrage '{self.pillar}': {len(queries)} queries → {len(filtered)} retenues")
            excluded = [q for q in queries if q not in filtered]
            if excluded:
                logger.debug(f"   Exclues: {excluded[:5]}{'...' if len(excluded) > 5 else ''}")

        return filtered

    # ─────────────────────────────────────────────────────────────────
    # COLLECTE PAR CONCEPT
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
                    added = self._add_article(self._parse_work(work))
                    if added:
                        collected += 1

                page += 1
                if page * self.config['per_page'] >= 10000:
                    break

            except Exception as e:
                logger.error(f"OpenAlex concept {concept_id}: {e}")
                break

    # ─────────────────────────────────────────────────────────────────
    # COLLECTE PAR RECHERCHE TEXTUELLE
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
                    added = self._add_article(self._parse_work(work))
                    if added:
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