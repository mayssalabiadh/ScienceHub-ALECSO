"""Collecteur ACL Anthology - VERSION ENRICHIE avec WANLP/ArabicNLP"""

import requests
import time
import logging
from bs4 import BeautifulSoup
from .base_collector import BaseCollector
from config import ACL_CONFIG

logger = logging.getLogger(__name__)


class ACLCollector(BaseCollector):
    """Collecteur ACL Anthology — conférences générales + workshops arabes (WANLP)"""

    def __init__(self, pillar, database):
        super().__init__('ACL', pillar, database)
        self.base_url = "https://aclanthology.org"
        self.timeout  = ACL_CONFIG.get('timeout', 30)
        self.headers  = {"User-Agent": "ScienceHub ALECSO (research@alecso.org)"}
        self.config   = ACL_CONFIG

        # Volumes généraux selon pilier
        self.general_volumes = self._generate_general_volumes()

        # Volumes WANLP/ArabicNLP (NOUVEAU - prioritaires)
        self.arabic_volumes = list(self.config.get('wanlp_volumes', {}).values())

    # ─────────────────────────────────────────────────────────────────
    # GÉNÉRATION DES VOLUMES
    # ─────────────────────────────────────────────────────────────────

    def _generate_general_volumes(self):
        """Génère les IDs de volumes valides selon le pilier"""
        volumes = []
        years   = self.config.get('years_to_collect', list(range(2021, 2026)))

        if self.pillar == 'sciences':
            for year in years:
                for venue in self.config.get('main_conferences', []):
                    if venue in ['acl', 'emnlp', 'naacl', 'eacl']:
                        for t in ['long', 'short']:
                            volumes.append(f"{year}.{venue}-{t}")
                    else:
                        volumes.append(f"{year}.{venue}-main")

            # Workshops généraux (hors arabe)
            for year in years:
                for ws in ['semeval', 'sigmorphon', 'wmt']:
                    volumes.append(f"{year}.{ws}-1")

        elif self.pillar == 'education':
            for year in years:
                volumes.append(f"{year}.bea-1")

        return volumes

    # ─────────────────────────────────────────────────────────────────
    # COLLECT PRINCIPAL
    # ─────────────────────────────────────────────────────────────────

    def collect(self, from_date, max_results=1000):
        """
        Collecte ENRICHIE :
        1. Volumes WANLP/ArabicNLP en PRIORITÉ (NOUVEAU)
        2. Conférences générales ensuite (existant)
        """

        # ── Étape 1 : Volumes WANLP/ArabicNLP (PRIORITÉ) ─────────────
        if self.pillar == 'sciences' and self.arabic_volumes:
            logger.info(f"ACL: Collecte WANLP/ArabicNLP ({len(self.arabic_volumes)} volumes - PRIORITÉ)")
            for vol_id in self.arabic_volumes:
                self._collect_volume_papers(vol_id, max_results)
                time.sleep(2)

        # ── Étape 2 : Volumes généraux ────────────────────────────────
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

    # ─────────────────────────────────────────────────────────────────
    # COLLECTE D'UN VOLUME (existant + enrichi)
    # ─────────────────────────────────────────────────────────────────

    def _collect_volume_papers(self, volume_id, max_results):
        """Collecte les papers d'un volume ACL Anthology"""

        volume_url = f"{self.base_url}/volumes/{volume_id}/"

        try:
            response = requests.get(
                volume_url,
                headers=self.headers,
                timeout=self.timeout
            )
            if response.status_code == 404:
                logger.debug(f"ACL volume {volume_id}: 404 (n'existe pas)")
                return 0

            response.raise_for_status()
            soup = BeautifulSoup(response.content, 'html.parser')
            papers = soup.find_all('p', class_='d-sm-flex')

            if not papers:
                logger.debug(f"ACL volume {volume_id}: Aucun paper trouvé")
                return 0

            collected = 0
            year  = volume_id.split('.')[0]
            venue = volume_id.split('.')[1] if '.' in volume_id else volume_id

            # ✅ Détecter si volume arabe pour enrichir les keywords
            is_arabic_focused_vol = any(
                kw in volume_id.lower()
                for kw in ['wanlp', 'arabicnlp', 'osact']
            )
            extra_kw = ', Arabic NLP, Arabic, Arab world' if is_arabic_focused_vol else ''

            for paper_div in papers:
                if collected >= max_results:
                    break
                try:
                    title_tag = paper_div.find('strong')
                    if not title_tag:
                        continue
                    title_link = title_tag.find('a')
                    if not title_link:
                        continue

                    title    = title_link.get_text(strip=True)
                    paper_id = title_link['href'].strip('/').split('/')[-1]
                    paper_url = f"{self.base_url}{title_link['href']}"

                    authors_span = paper_div.find('span', class_='d-block')
                    authors = authors_span.get_text(strip=True) if authors_span else ''

                    pdf_link = paper_div.find('a', class_='badge-primary', string='pdf')
                    pdf_url  = f"{self.base_url}{pdf_link['href']}" if pdf_link else ''

                    self.articles.append({
                        'id':        paper_id,
                        'title':     title,
                        'authors':   authors,
                        'abstract':  '',
                        'date':      f"{year}-06-01",
                        'url':       paper_url,
                        'doi':       '',
                        'keywords':  f"ACL Anthology, {venue}, NLP, Computational Linguistics{extra_kw}",
                        'citations': 0,
                        'venue':     venue,
                        'pdf_url':   pdf_url
                    })
                    collected += 1

                except Exception as e:
                    logger.warning(f"ACL parsing error in {volume_id}: {e}")
                    continue

            if collected > 0:
                marker = " ✅ (Arabic)" if is_arabic_focused_vol else ""
                logger.info(f"ACL volume {volume_id}{marker}: {collected} papers")

            return collected

        except requests.exceptions.HTTPError as e:
            if e.response.status_code != 404:
                logger.error(f"ACL volume {volume_id}: HTTP {e.response.status_code}")
            return 0
        except Exception as e:
            logger.error(f"ACL volume {volume_id}: {e}")
            return 0