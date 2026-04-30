""" Collecteur Zenodo — ScienceHub ALECSO """

import requests
import time
import logging
from .base_collector import BaseCollector
from config.config_collectors import ZENODO_CONFIG
from datetime import datetime, timezone

logger = logging.getLogger(__name__)

MAX_PAGES_PER_QUERY = 15
EARLY_STOP_EMPTY    = 3
ZENODO_PER_PAGE     = 25


class ZenodoCollector(BaseCollector):

    def __init__(self, database):
        super().__init__('Zenodo', 'culture', database)
        self.base_url = "https://zenodo.org/api/records"
        self.timeout  = ZENODO_CONFIG.get('timeout', 30)

        # queries générales tirées du config 
        self.general_queries = ZENODO_CONFIG.get('queries', [])

    def collect(self, from_date, max_results=1000):
        from_dt = datetime.strptime(from_date, "%Y-%m-%d")

        # ── Étape 1 : Queries générales ───────────────────────────────
        max_general     = max_results // 2
        max_per_query   = max(30, max_general // len(self.general_queries)) if self.general_queries else 0

        logger.info(f"Zenodo: Collecte générale ({len(self.general_queries)} queries)")
        for query in self.general_queries:
            if len(self.articles) >= max_results:
                break
            self._collect_by_query(query, from_dt, max_per_query)
            time.sleep(2)

        # ── Étape 2 : Queries arabes ──────────────────────────────────
        arabic_queries = ZENODO_CONFIG.get('arabic_queries', [])
        max_arabic     = max_results // 2
        max_per_arabic = max(30, max_arabic // len(arabic_queries)) if arabic_queries else 0

        logger.info(f"Zenodo: Collecte arabe ({len(arabic_queries)} requêtes)")
        for query in arabic_queries:
            if len(self.articles) >= max_results:
                break
            self._collect_by_query(query, from_dt, max_per_arabic)
            time.sleep(2)

        logger.info(f"Zenodo: Total {len(self.articles)} articles collectés")
        return len(self.articles)

    def _collect_by_query(self, query, from_dt, max_results):
        page        = 1
        collected   = 0
        empty_pages = 0

        while collected < max_results and page <= MAX_PAGES_PER_QUERY:
            try:
                params = {
                    'q':      query,
                    'size':   min(ZENODO_PER_PAGE, max_results - collected),
                    'page':   page,
                    'sort':   'mostrecent',
                    'status': 'published'
                }
                response = requests.get(
                    self.base_url, params=params, timeout=self.timeout,
                    headers={'Accept': 'application/json'}
                )
                response.raise_for_status()

                hits = response.json().get('hits', {}).get('hits', [])
                if not hits:
                    break

                new_this_page = 0

                for item in hits:
                    try:
                        metadata     = item.get('metadata', {})
                        pub_date_str = metadata.get('publication_date', '')
                        if not pub_date_str:
                            continue
                        try:
                            pub_dt = datetime.strptime(pub_date_str[:10], "%Y-%m-%d").replace(tzinfo=timezone.utc)
                            now = datetime.now(timezone.utc)
                            # anti futur strict
                            if pub_dt > now:
                                logger.warning(f"[ZENODO] Future date ignorée: {pub_date_str}")
                                continue
                        except ValueError:
                            continue

                        # aussi rendre from_dt comparable
                        from_dt = from_dt.replace(tzinfo=timezone.utc)

                        if pub_dt < from_dt:
                            continue

                        creators = metadata.get('creators', [])
                        authors  = ' | '.join([c.get('name', '') for c in creators if c.get('name')])
                        links    = item.get('links', {})
                        html_url = links.get('self_html', '') or links.get('html', '')

                        added = self._add_article({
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
                        if added:
                            collected     += 1
                            new_this_page += 1

                    except Exception as e:
                        logger.warning(f"Zenodo parsing error: {e}")
                        continue

                logger.info(
                    f"Zenodo '{query[:40]}' page {page}/{MAX_PAGES_PER_QUERY}: "
                    f"{len(hits)} résultats, {collected} collectés"
                )

                if new_this_page == 0:
                    empty_pages += 1
                    if empty_pages >= EARLY_STOP_EMPTY:
                        logger.debug(f"Zenodo '{query[:40]}': early-stop")
                        break
                else:
                    empty_pages = 0

                page  += 1
                time.sleep(1)

            except requests.exceptions.HTTPError as e:
                if e.response.status_code == 429:
                    logger.warning("Zenodo rate limit (429), pause 60s...")
                    time.sleep(60)
                    continue
                elif e.response.status_code == 500:
                    logger.error(f"Zenodo HTTP 500 pour '{query[:40]}', skip")
                    break
                else:
                    logger.error(f"Zenodo HTTP {e.response.status_code}: {e}")
                    break
            except Exception as e:
                logger.error(f"Zenodo query '{query[:40]}' page {page}: {e}")
                break

        if collected > 0:
            logger.info(f"Zenodo '{query[:40]}': total = {collected}")
        return collected