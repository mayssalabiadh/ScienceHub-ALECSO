"""
ScienceHub ALECSO — Agent 2 : Orchestrateur principal
Coordonne tous les modules d'analyse dans l'ordre logique.
"""

from __future__ import annotations
import os
import json
import time
from datetime import datetime
from pathlib import Path

import pandas as pd
from loguru import logger

from database.db import get_cursor
from .descriptive_stats import DescriptiveStats
from .temporal_trends import TemporalTrends
from .comparative_analysis import ComparativeAnalysis
from .clustering import ThematicClustering
from .regression import RegressionAnalysis
from .anomaly_detection import AnomalyDetector
from .visualizer import Visualizer


class AnalysisEngine:
    """
    Orchestrateur de l'Agent 2.
    Charge les données, appelle chaque module, sauvegarde les résultats.
    """

    def __init__(self, config: dict):
        self.config = config
        self._create_output_dirs()
        self.visualizer = Visualizer(config)
        self.df_articles  = None
        self.df_entities  = None

    # -----------------------------------------------
    # Initialisation
    # -----------------------------------------------

    def _create_output_dirs(self) -> None:
        """Crée les dossiers de sortie si absents."""
        for key, path in self.config.get("outputs", {}).items():
            Path(path).mkdir(parents=True, exist_ok=True)
        logger.info("Dossiers outputs créés")

    # -----------------------------------------------
    # Chargement données
    # -----------------------------------------------

    def load_data(self) -> None:
        """
        Charge les données depuis PostgreSQL dans des DataFrames Pandas.
        Deux tables : articles + extracted_entities.
        """
        logger.info("Chargement données depuis PostgreSQL...")

        with get_cursor() as cur:

            # --- Articles ---
            cur.execute("""
            SELECT
                id,
                title,
                abstract,
                authors,
                keywords,
                publication_year,
                primary_topic,
                source,
                pillar,
                region,
                citations_count        AS citation_count,
                is_arabic_focused      AS is_arabic,
                num_authors,
                publication_type,
                venue,
                country_affiliations,
                metadata
            FROM articles
            ORDER BY id
            """)
            rows = cur.fetchall()
            cols = [desc[0] for desc in cur.description]
            self.df_articles = pd.DataFrame(rows, columns=cols)
            logger.info(f"Articles chargés : {len(self.df_articles)} lignes")

            # --- Entités ---
            cur.execute("""
                SELECT
                    article_id,
                    entity_type,
                    normalized_text,
                    confidence,
                    source_field,
                    model_used
                FROM extracted_entities
            """)
            rows = cur.fetchall()
            cols = [desc[0] for desc in cur.description]
            self.df_entities = pd.DataFrame(rows, columns=cols)
            logger.info(f"Entités chargées : {len(self.df_entities)} lignes")

        self._preprocess()

    def _preprocess(self) -> None:
        df = self.df_articles

        # Types corrects
        df["publication_year"] = pd.to_numeric(df["publication_year"], errors="coerce")
        df["citation_count"]   = pd.to_numeric(df["citation_count"],   errors="coerce").fillna(0)
        df["is_arabic"]        = df["is_arabic"].astype(bool)
        df["num_authors"]      = pd.to_numeric(df["num_authors"],      errors="coerce").fillna(1)

        # Région : déjà dans la table MAIS on garde notre colonne normalisée
        df["region"] = df["is_arabic"].map({
            True:  "Monde arabe",
            False: "International"
        })

        # Langue dérivée
        df["language"] = df["is_arabic"].map({
            True:  "ar",
            False: "en"
        })

        # Filtrer années hors scope
        df = df[df["publication_year"].between(2010, 2026)].copy()

        self.df_articles = df
        logger.info(f"Prétraitement OK : {len(df)} articles après filtrage")

    # -----------------------------------------------
    # Sauvegarde
    # -----------------------------------------------

    def _save_results(self, module_name: str, results: dict) -> None:
        """Sauvegarde les résultats JSON d'un module."""
        out_path = Path(self.config["outputs"]["stats_dir"]) / f"{module_name}_results.json"
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(results, f, ensure_ascii=False, indent=2, default=str)
        logger.info(f"Résultats sauvegardés : {out_path}")

    def _save_dataframe(self, df: pd.DataFrame, name: str) -> None:
        """Sauvegarde un DataFrame en CSV et Pickle."""
        base = Path(self.config["outputs"]["data_dir"]) / name
        df.to_csv(f"{base}.csv", index=False, encoding="utf-8")
        df.to_pickle(f"{base}.pkl")
        logger.info(f"DataFrame sauvegardé : {base}.csv + .pkl")

    # -----------------------------------------------
    # Modules
    # -----------------------------------------------

    def run_module(self, module_name: str) -> dict:
        """Lance un module spécifique."""
        if self.df_articles is None:
            self.load_data()

        start = time.time()
        logger.info(f"=== Module {module_name} ===")

        if module_name == "descriptive":
            results = self._run_descriptive()
        elif module_name == "temporal":
            results = self._run_temporal()
        elif module_name == "comparative":
            results = self._run_comparative()
        elif module_name == "clustering":
            results = self._run_clustering()
        elif module_name == "regression":
            results = self._run_regression()
        else:
            raise ValueError(f"Module inconnu : {module_name}")

        duration = round(time.time() - start, 2)
        results["duration_s"] = duration
        results["module"] = module_name
        results["timestamp"] = datetime.now().isoformat()

        self._save_results(module_name, results)
        logger.info(f"Module {module_name} terminé en {duration}s")
        return results

    def run_all(self) -> dict:
        """Lance tous les modules dans l'ordre logique."""
        if self.df_articles is None:
            self.load_data()

        start_total = time.time()
        rapport = {}

        for module in ["descriptive", "temporal", "comparative", "clustering", "regression"]:
            try:
                rapport[module] = self.run_module(module)
            except Exception as e:
                logger.error(f"Module {module} échoué : {e}")
                rapport[module] = {"error": str(e)}

        rapport["total_duration_s"] = round(time.time() - start_total, 2)
        rapport["timestamp"] = datetime.now().isoformat()

        # Rapport global
        self._save_results("global", rapport)
        logger.info(f"Agent 2 terminé en {rapport['total_duration_s']}s")
        return rapport

    # -----------------------------------------------
    # Implémentations modules
    # -----------------------------------------------

    def _run_descriptive(self) -> dict:
        module = DescriptiveStats(self.config, self.visualizer)
        df_stats = module.compute(self.df_articles, self.df_entities)
        self._save_dataframe(df_stats, "descriptive_stats")
        return module.results

    def _run_temporal(self) -> dict:
        module = TemporalTrends(self.config, self.visualizer)
        df_trends = module.compute(self.df_articles)
        self._save_dataframe(df_trends, "temporal_trends")
        return module.results

    def _run_comparative(self) -> dict:
        module = ComparativeAnalysis(self.config, self.visualizer)
        df_comp = module.compute(self.df_articles, self.df_entities)
        self._save_dataframe(df_comp, "comparative_analysis")
        return module.results

    def _run_clustering(self) -> dict:
        module = ThematicClustering(self.config, self.visualizer)
        df_clusters = module.compute(self.df_articles)
        self._save_dataframe(df_clusters, "clusters")
        return module.results

    def _run_regression(self) -> dict:
        anomaly = AnomalyDetector(self.config)
        df_clean = anomaly.remove_outliers(self.df_articles)
        module = RegressionAnalysis(self.config, self.visualizer)
        module.compute(df_clean)
        return module.results