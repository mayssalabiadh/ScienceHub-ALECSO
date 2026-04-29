"""Collecteur ACL Anthology - ScienceHub ALECSO """

import re
import requests
import time
import logging
from bs4 import BeautifulSoup
from .base_collector import BaseCollector
from config.config_collectors import ACL_CONFIG

logger = logging.getLogger(__name__)


class ACLCollector(BaseCollector):
    def __init__(self, pillar, database):
        super().__init__('ACL', pillar, database)
        self.base_url = "https://aclanthology.org"
        self.timeout = ACL_CONFIG.get('timeout', 30)
        self.headers = {"User-Agent": "ScienceHub ALECSO (research@alecso.org)"}
        self.config = ACL_CONFIG
        self.general_volumes = self._generate_general_volumes()
        self.arabic_volumes = list(self.config.get('wanlp_volumes', {}).values())

    def _generate_general_volumes(self):
        """Génère la liste des volumes ACL à collecter selon le pilier."""
        volumes = []
        years = self.config.get('years_to_collect', list(range(2016, 2026)))

        if self.pillar == 'sciences':
            main_conferences = self.config.get('main_conferences', [])
            for year in years:
                for venue in main_conferences:
                    if venue in ['acl', 'emnlp', 'naacl']:
                        for t in ['long', 'short']:
                            volumes.append(f"{year}.{venue}-{t}")
                    else:
                        volumes.append(f"{year}.{venue}-main")

            arabic_ws = {'wanlp', 'arabicnlp', 'osact'}
            general_workshops = [
                ws for ws in self.config.get('workshops', [])
                if ws not in arabic_ws
            ]
            for year in years:
                for ws in general_workshops:
                    volumes.append(f"{year}.{ws}-1")

        elif self.pillar == 'education':
            for year in years:
                if 'bea' in self.config.get('workshops', []):
                    volumes.append(f"{year}.bea-1")

        return volumes

    def collect(self, from_date, max_results=1000):
        """Collecte les articles ACL Anthology."""
        if self.pillar == 'sciences' and self.arabic_volumes:
            logger.info(f"ACL: Collecte WANLP/ArabicNLP ({len(self.arabic_volumes)} volumes - PRIORITÉ)")
            for vol_id in self.arabic_volumes:
                self._collect_volume_papers(vol_id, max_results)
                time.sleep(2)
        
        remaining = max_results - len(self.articles)
        if remaining > 0:
            logger.info(f"ACL ({self.pillar}): Collecte générale ({len(self.general_volumes)} volumes)")
            for vol_id in self.general_volumes:
                if len(self.articles) >= max_results:
                    break
                self._collect_volume_papers(vol_id, max_results - len(self.articles))
                time.sleep(2)
        
        logger.info(f"ACL ({self.pillar}): Total {len(self.articles)} papers collectés")
        return len(self.articles)

    def _collect_volume_papers(self, volume_id, max_results):
        """Collecte les articles d'un volume ACL spécifique."""
        volume_url = f"{self.base_url}/volumes/{volume_id}/"
        try:
            response = requests.get(volume_url, headers=self.headers, timeout=self.timeout)
            if response.status_code == 404:
                logger.debug(f"ACL volume {volume_id}: 404 Not Found")
                return 0
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            
            papers = (
                soup.find_all('p', class_='d-sm-flex')
                or soup.find_all('div', class_='acl-paper-row')
                or soup.find_all('div', class_='paper-card')
            )
            
            year = volume_id.split('.')[0]
            venue = volume_id.split('.')[1] if '.' in volume_id else volume_id
            is_arabic = any(kw in volume_id.lower() for kw in ['wanlp', 'arabicnlp', 'osact'])
            extra_kw = ', Arabic NLP, Arabic, Arab world' if is_arabic else ''
            
            if papers:
                return self._parse_from_elements(papers, volume_id, year, venue, is_arabic, extra_kw, max_results)
            
            return self._parse_from_links(soup, volume_id, year, venue, is_arabic, extra_kw, max_results)
            
        except requests.exceptions.HTTPError as e:
            if e.response.status_code != 404:
                logger.error(f"ACL volume {volume_id}: HTTP {e.response.status_code}")
            return 0
        except Exception as e:
            logger.error(f"ACL volume {volume_id}: {type(e).__name__}: {e}")
            return 0

    def _extract_authors(self, paper_div):
        """Extrait la liste des auteurs depuis un élément paper."""
        for cls in ['authors', 'd-block', 'acl-authors']:
            tag = paper_div.find('span', class_=cls)
            if tag:
                return tag.get_text(strip=True).replace('by ', '').strip()
        return ''

    def _parse_from_elements(self, papers, volume_id, year, venue, is_arabic, extra_kw, max_results):
        """Parse les articles depuis les éléments HTML structurés."""
        collected = 0
        for paper_div in papers:
            if collected >= max_results:
                break
            try:
                title_tag = paper_div.find('strong') or paper_div.find('span', class_='title')
                title_link = title_tag.find('a') if title_tag else None
                
                if not title_link:
                    title_link = paper_div.find('a', href=re.compile(r'^/\d{4}\.'))
                if not title_link:
                    continue

                title = title_link.get_text(strip=True)
                if not title or len(title) < 5:
                    continue

                href = title_link['href'].rstrip('/')
                paper_id = href.lstrip('/')
                paper_url = f"{self.base_url}{href}"

                authors = self._extract_authors(paper_div)
                
                pdf_link = paper_div.find('a', class_='badge-primary', string='pdf')
                pdf_url = f"{self.base_url}{pdf_link['href']}" if pdf_link else ''

                added = self._add_article({
                    'id': paper_id,
                    'title': title,
                    'authors': authors,
                    'abstract': '',
                    'date': f"{year}-06-01",
                    'url': paper_url,
                    'doi': '',
                    'keywords': f"ACL Anthology, {venue}, NLP{extra_kw}",
                    'citations': 0,
                    'venue': venue,
                    'pdf_url': pdf_url,
                })
                if added:
                    collected += 1
            except Exception as e:
                logger.warning(f"ACL parse error {volume_id}: {type(e).__name__}: {e}")
                continue
        
        if collected > 0:
            marker = " ✅ (Arabic)" if is_arabic else ""
            logger.info(f"ACL volume {volume_id}{marker}: {collected} papers [CSS]")
        return collected

    def _parse_from_links(self, soup, volume_id, year, venue, is_arabic, extra_kw, max_results):
        """Fallback: parsing via liens href lorsque les sélecteurs CSS échouent."""
        paper_link_re = re.compile(r'^/\d{4}\.[a-zA-Z][\w\-\.]+\.\d+/?$', re.IGNORECASE)
        
        links = soup.find_all('a', href=paper_link_re)
        collected = 0
        seen_hrefs = set()
        
        for link in links:
            if collected >= max_results:
                break
            
            href = link.get('href', '').strip().rstrip('/')
            if not href or href in seen_hrefs:
                continue
            seen_hrefs.add(href)
            
            try:
                title = link.get_text(strip=True)
                if not title or len(title) < 5:
                    continue
                
                paper_id = href.lstrip('/')
                paper_url = f"{self.base_url}{href}"
                
                added = self._add_article({
                    'id': paper_id,
                    'title': title,
                    'authors': '',
                    'abstract': '',
                    'date': f"{year}-06-01",
                    'url': paper_url,
                    'doi': '',
                    'keywords': f"ACL Anthology, {venue}, NLP{extra_kw}",
                    'citations': 0,
                    'venue': venue,
                    'pdf_url': '',
                })
                if added:
                    collected += 1
            except Exception as e:
                logger.warning(f"ACL fallback error {volume_id}: {type(e).__name__}: {e}")
                continue
        
        if collected > 0:
            marker = " ✅ (Arabic)" if is_arabic else ""
            logger.info(f"ACL volume {volume_id}{marker}: {collected} papers [fallback]")
        return collected