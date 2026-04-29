"""Collecteur Semantic Scholar - ScienceHub ALECSO """

import requests
import time
import logging
from .base_collector import BaseCollector
from config.config_collectors import SEMANTIC_SCHOLAR_CONFIG

logger = logging.getLogger(__name__)
_BASE_DELAY = 3  # délai entre requêtes réussies


class SemanticScholarCollector(BaseCollector):
    def __init__(self, pillar, database):
        super().__init__('SemanticScholar', pillar, database)
        self.config = SEMANTIC_SCHOLAR_CONFIG

    def collect(self, from_date, max_results=1000):
        if not from_date:
            logger.warning("from_date manquant pour SemanticScholar")
            return 0
        
        year = from_date.split('-')[0]
        
        # Requêtes générales
        general_queries = self.config.get('queries', [])
        max_general = max_results // 2
        max_per_query = max(50, max_general // len(general_queries)) if general_queries else 0
        
        logger.info(f"SemanticScholar: Collecte générale ({len(general_queries)} requêtes)")
        for query in general_queries:
            if len(self.articles) >= max_results:
                break
            self._collect_by_query(query, year, max_per_query)
            time.sleep(_BASE_DELAY)
        
        # Requêtes arabes
        arabic_queries = self.config.get('arabic_queries', [])
        max_arabic = max_results // 2
        max_per_arabic = max(50, max_arabic // len(arabic_queries)) if arabic_queries else 0
        
        logger.info(f"SemanticScholar: Collecte arabe ({len(arabic_queries)} requêtes)")
        for query in arabic_queries:
            if len(self.articles) >= max_results:
                break
            self._collect_by_query(query, year, max_per_arabic)
            time.sleep(_BASE_DELAY)
        
        logger.info(f"SemanticScholar: Total {len(self.articles)} articles collectés")
        return len(self.articles)

    def _collect_by_query(self, query, year, max_results):
        """Collecte avec retry exponentiel sur 429"""
        params = {
            'query': query, 'year': f'{year}-',
            'limit': min(100, max_results),
            'fields': 'paperId,title,authors,abstract,year,url,citationCount'
        }
        
        max_retries = 4
        
        for attempt in range(max_retries):
            try:
                headers = {"x-api-key": self.config.get("api_key", "")}
                response = requests.get(
                    f"{self.config['base_url']}/paper/search",
                    params=params, headers=headers, timeout=self.config.get('timeout', 30)
                ) 
                
                if response.status_code == 429:
                    wait = (2 ** attempt) * 5
                    logger.warning(
                        f"SemanticScholar 429 ('{query[:35]}'): "
                        f"tentative {attempt + 1}/{max_retries}, attente {wait}s..."
                    )
                    time.sleep(wait)
                    continue
                
                response.raise_for_status()
                papers = response.json().get('data', [])
                
                collected = 0
                for paper in papers:
                    if collected >= max_results:
                        break
                    
                    added = self._add_article({
                        'id': paper.get('paperId', ''),
                        'title': paper.get('title', ''),
                        'authors': ' | '.join([a.get('name', '') for a in paper.get('authors', [])[:5]]),
                        'abstract': (paper.get('abstract') or '')[:1000],
                        'date': str(paper.get('year', '')),
                        'url': paper.get('url', ''), 'doi': '',
                        'keywords': query, 'citations': paper.get('citationCount', 0)
                    })
                    if added:
                        collected += 1
                
                if collected > 0:
                    logger.info(f"SemanticScholar '{query[:40]}': {collected} articles")
                return
                
            except requests.exceptions.HTTPError as e:
                status = e.response.status_code if e.response else '?'
                if status == 429:
                    wait = (2 ** attempt) * 5
                    logger.warning(f"SemanticScholar 429: attente {wait}s...")
                    time.sleep(wait)
                elif attempt == max_retries - 1:
                    logger.error(f"SemanticScholar abandon HTTP {status} après {max_retries} tentatives")
                else:
                    time.sleep(5 * (attempt + 1))
                    
            except requests.exceptions.ConnectionError:
                if attempt == max_retries - 1:
                    logger.error(f"SemanticScholar connexion impossible ('{query[:35]}')")
                else:
                    time.sleep(5)
                    
            except requests.exceptions.Timeout:
                logger.warning(f"SemanticScholar timeout ('{query[:35]}'): tentative {attempt + 1}/{max_retries}")
                time.sleep(5)
                
            except Exception as e:
                logger.error(f"SemanticScholar erreur ('{query[:35]}'): {e}")
                return