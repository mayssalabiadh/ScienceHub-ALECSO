"""Classe de base pour tous les collecteurs - ScienceHub ALECSO"""

import logging
import time
from abc import ABC, abstractmethod
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)


class BaseCollector(ABC):
    """Classe abstraite pour les collecteurs"""

    def __init__(self, source_name, pillar, database):
        self.source_name = source_name
        self.pillar = pillar
        self.database = database
        self.articles = []
        self.errors = []
        self._seen_ids = set() 

    @abstractmethod
    def collect(self, from_date, max_results=1000):
        """Méthode à implémenter par chaque collecteur"""
        pass

    def _add_article(self, article: dict) -> bool:
        """
        Ajoute un article en évitant les doublons mémoire.
        Retourne True si ajouté, False si déjà présent.
        """
        article_id = str(article.get("id", "")).strip()
        
        if article_id:
            if article_id in self._seen_ids:
                return False
            self._seen_ids.add(article_id)
        
        self.articles.append(article)
        return True

    def save_articles(self):
        """Sauvegarde les articles collectés."""
        if not self.articles:
            logger.warning(f"{self.source_name}: Aucun article à sauvegarder")
            return 0, 0, []          #saved_ids vide

        # database.save_articles retourne (saved, duplicates, saved_ids)
        saved, duplicates, saved_ids = self.database.save_articles(
            self.articles, self.source_name, self.pillar
        )
        return saved, duplicates, saved_ids

    def run_collection(self, from_date=None, max_results=1000):
        """Execute la collecte complète avec gestion d'erreurs"""
        start_time = time.time()

        if from_date is None:
            from_date = self.database.get_last_collection_date(
                self.source_name, self.pillar
            )
            if from_date is None:
                from_date = (datetime.now() - timedelta(days=7)).strftime('%Y-%m-%d')

        logger.info(f"{self.source_name} ({self.pillar}): Collecte depuis {from_date}")

        try:
            collected = self.collect(from_date, max_results)

            # FIX: save_articles retourne maintenant 3 valeurs
            saved, duplicates, saved_ids = self.database.save_articles(
                self.articles, self.source_name, self.pillar
            )
            duration = int(time.time() - start_time)

            self.database.save_collection_history(
                source=self.source_name, pillar=self.pillar,
                last_update_date=from_date,
                collected=collected, saved=saved, duplicates=duplicates,
                status='success', duration=duration
            )

            logger.info(
                f"{self.source_name} ({self.pillar}): "
                f"{collected} collectés, {saved} nouveaux, "
                f"{duplicates} doublons ({duration}s)"
            )

            return {
                'source':     self.source_name,
                'pillar':     self.pillar,
                'collected':  collected,
                'saved':      saved,
                'duplicates': duplicates,
                'saved_ids':  saved_ids,  
                'status':     'success',
                'duration':   duration
            }

        except Exception as e:
            duration  = int(time.time() - start_time)
            error_msg = str(e)

            logger.error(f"{self.source_name} ({self.pillar}): ERREUR - {error_msg}")

            self.database.save_collection_history(
                source=self.source_name, pillar=self.pillar,
                last_update_date=from_date,
                collected=0, saved=0, duplicates=0,
                status='error', error=error_msg, duration=duration
            )

            return {
                'source':     self.source_name,
                'pillar':     self.pillar,
                'collected':  0,
                'saved':      0,
                'duplicates': 0,
                'saved_ids':  [],         
                'status':     'error',
                'error':      error_msg,
                'duration':   duration
            }
        
    def reset_articles(self):
        """Réinitialise la liste des articles"""
        self.articles = []
        self.errors = []
        self._seen_ids = set()