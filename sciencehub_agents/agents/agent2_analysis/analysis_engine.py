"""
ScienceHub ALECSO — Agent 2 : Orchestrateur principal
Coordonne tous les modules d'analyse dans l'ordre logique.
"""

from __future__ import annotations
import json
import sys
import time
from datetime import datetime
from pathlib import Path

_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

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

FULL_CORPUS_MODULES = {"clustering", "regression"}


class AnalysisEngine:

    def __init__(self, config: dict):
        self.config       = config
        self.visualizer   = Visualizer(config)
        self.df_articles  = None
        self.df_entities  = None
        # Flag interne : filtre déjà appliqué au chargement courant
        # None = pas encore chargé / corpus complet
        # dict = {"article_ids": [...], "since_date": "YYYY-MM-DD"}
        self._active_filter: dict | None = None
        self._create_output_dirs()

    # -----------------------------------------------
    # Initialisation
    # -----------------------------------------------

    def _create_output_dirs(self) -> None:
        for path in self.config.get("outputs", {}).values():
            Path(path).mkdir(parents=True, exist_ok=True)
        logger.info("Dossiers outputs créés")

    # -----------------------------------------------
    # Chargement données
    # -----------------------------------------------

    def load_data(
        self,
        article_ids: list[int] | None = None,
        since_date:  str | None       = None,
    ) -> None:
        """
        Charge articles + entités depuis PostgreSQL.

        Args:
            article_ids : IDs ciblés (pipeline mensuel via Agent5)
            since_date  : date ISO YYYY-MM-DD — articles depuis cette date
            Aucun filtre → corpus complet (mode analyse complète).
        """
        where_clause, params = self._build_where(article_ids, since_date)

        if where_clause:
            logger.info(f"Chargement filtré → {where_clause} | params={params}")
        else:
            logger.info("Chargement corpus complet depuis PostgreSQL...")

        with get_cursor() as cur:

            # ── Articles ──────────────────────────────────────────────
            cur.execute(f"""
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
                    citations_count   AS citation_count,
                    is_arabic_focused AS is_arabic,
                    num_authors,
                    publication_type,
                    venue,
                    country_affiliations,
                    metadata
                FROM articles
                {where_clause}
                ORDER BY id
            """, params)
            rows = cur.fetchall()
            cols = [desc[0] for desc in cur.description]
            self.df_articles = pd.DataFrame(rows, columns=cols)
            logger.info(f"Articles chargés : {len(self.df_articles)} lignes")

            # ── Entités — cohérentes avec le filtre articles ──────────
            if article_ids:
                ent_where  = "WHERE article_id = ANY(%(ids)s)"
                ent_params = {"ids": article_ids}
            elif since_date:
                ent_where  = """
                    WHERE article_id IN (
                        SELECT id FROM articles WHERE date >= %(since)s
                    )
                """
                ent_params = {"since": since_date}
            else:
                ent_where, ent_params = "", {}

            cur.execute(f"""
                SELECT
                    article_id,
                    entity_type,
                    normalized_text,
                    confidence,
                    source_field,
                    model_used
                FROM extracted_entities
                {ent_where}
            """, ent_params)
            rows = cur.fetchall()
            cols = [desc[0] for desc in cur.description]
            self.df_entities = pd.DataFrame(rows, columns=cols)
            logger.info(f"Entités chargées : {len(self.df_entities)} lignes")

        # Mémoriser le filtre actif pour éviter les rechargements inutiles
        self._active_filter = {
            "article_ids": article_ids,
            "since_date":  since_date,
        }
        self._preprocess()

    @staticmethod
    def _build_where(
        article_ids: list[int] | None,
        since_date:  str | None,
    ) -> tuple[str, dict]:
        if article_ids:
            return "WHERE id = ANY(%(ids)s)", {"ids": article_ids}
        if since_date:
            return "WHERE date >= %(since)s", {"since": since_date}
        return "", {}

    def _filter_matches(
        self,
        article_ids: list[int] | None,
        since_date:  str | None,
    ) -> bool:
        """
        Vérifie si les données en mémoire correspondent déjà au filtre demandé.
        Évite un rechargement inutile quand run_all appelle run_module.
        """
        if self._active_filter is None:
            return False
        return (
            self._active_filter["article_ids"] == article_ids
            and self._active_filter["since_date"] == since_date
        )

    def _preprocess(self) -> None:
        df = self.df_articles

        df["publication_year"] = pd.to_numeric(df["publication_year"], errors="coerce")
        df["citation_count"]   = pd.to_numeric(df["citation_count"],   errors="coerce").fillna(0)
        df["is_arabic"]        = df["is_arabic"].astype(bool)
        df["num_authors"]      = pd.to_numeric(df["num_authors"],      errors="coerce").fillna(1)
        df["region"]           = df["is_arabic"].map({True: "Monde arabe", False: "International"})
        df["language"]         = df["is_arabic"].map({True: "ar", False: "en"})

        # FIX: publication_year en Int64 (nullable) pour éviter NaN → int crash
        df["publication_year"] = df["publication_year"].astype("Int64")

        before = len(df)

        # FIX: garder les articles sans année plutôt que de les supprimer
        # Les articles frais peuvent avoir publication_year NULL avant fix_quality
        df = df[
            df["publication_year"].isna() |
            df["publication_year"].between(2010, 2026)
        ].copy()

        after = len(df)
        logger.info(f"Prétraitement OK : {after} articles après filtrage")

        if after == 0:
            logger.error(
                f"⚠️  0 articles sur {before} ont passé le filtre — "
                f"publication_year stats: {self.df_articles['publication_year'].describe()}"
            )

        self.df_articles = df
        
    # -----------------------------------------------
    # Sauvegarde
    # -----------------------------------------------

    def _save_results(self, module_name: str, results: dict) -> None:
        out_path = Path(self.config["outputs"]["stats_dir"]) / f"{module_name}_results.json"
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(results, f, ensure_ascii=False, indent=2, default=str)
        logger.info(f"Résultats sauvegardés : {out_path}")

    def _save_dataframe(self, df: pd.DataFrame, name: str) -> None:
        base = Path(self.config["outputs"]["data_dir"]) / name
        df.to_csv(f"{base}.csv", index=False, encoding="utf-8")
        df.to_pickle(f"{base}.pkl")
        logger.info(f"DataFrame sauvegardé : {base}.csv + .pkl")

    # -----------------------------------------------
    # run_module — chargement intelligent
    # -----------------------------------------------

    def run_module(
        self,
        module_name: str,
        article_ids: list[int] | None = None,
        since_date:  str | None       = None,
    ) -> dict:
        """
        Lance un module spécifique.
        Ne recharge PAS les données si _active_filter correspond déjà
        au filtre demandé (cas run_all → run_module).
        """
        has_filter = article_ids is not None or since_date is not None

        if has_filter and module_name in FULL_CORPUS_MODULES:
            logger.warning(
                f"⚠️  Module '{module_name}' conçu pour le corpus complet — "
                f"résultats sur sous-ensemble peuvent être peu représentatifs."
            )

        # Charger seulement si nécessaire
        if not self._filter_matches(article_ids, since_date):
            self.load_data(article_ids=article_ids, since_date=since_date)
        else:
            logger.debug(f"Module {module_name} : données déjà chargées avec ce filtre — skip reload")

        start = time.time()
        logger.info(f"=== Module {module_name} ===")

        dispatch = {
            "descriptive": self._run_descriptive,
            "temporal":    self._run_temporal,
            "comparative": self._run_comparative,
            "clustering":  self._run_clustering,
            "regression":  self._run_regression,
        }
        if module_name not in dispatch:
            raise ValueError(f"Module inconnu : {module_name}")

        results = dispatch[module_name]()
        results.update({
            "duration_s": round(time.time() - start, 2),
            "module":     module_name,
            "timestamp":  datetime.now().isoformat(),
            "filter": {
                "article_ids": article_ids,
                "since_date":  since_date,
                "mode": "ids" if article_ids else ("since" if since_date else "full_corpus"),
            },
        })

        self._save_results(module_name, results)
        logger.info(f"Module {module_name} terminé en {results['duration_s']}s")
        return results

    # -----------------------------------------------
    # run_all — chargement unique garanti
    # -----------------------------------------------

    def run_all(
        self,
        article_ids: list[int] | None = None,
        since_date:  str | None       = None,
    ) -> dict:
        """
        Lance tous les modules dans l'ordre logique.
        Charge les données UNE SEULE FOIS grâce à _active_filter.
        """
        # Chargement unique ici — run_module verra _filter_matches=True et skipera
        self.load_data(article_ids=article_ids, since_date=since_date)

        start_total = time.time()
        rapport     = {}

        for module in ["descriptive", "temporal", "comparative", "clustering", "regression"]:
            try:
                # Filtre déjà chargé → run_module ne rechargera pas
                rapport[module] = self.run_module(
                    module,
                    article_ids=article_ids,
                    since_date=since_date,
                )
            except Exception as e:
                logger.error(f"Module {module} échoué : {e}")
                rapport[module] = {"error": str(e)}

        rapport["total_duration_s"] = round(time.time() - start_total, 2)
        rapport["timestamp"]        = datetime.now().isoformat()

        self._save_results("global", rapport)
        logger.info(f"Agent 2 terminé en {rapport['total_duration_s']}s")

        # Reset flag — prochaine invocation repart proprement
        self._active_filter = None
        return rapport

    # -----------------------------------------------
    # Implémentations modules (inchangées)
    # -----------------------------------------------

    def _run_descriptive(self) -> dict:
        module   = DescriptiveStats(self.config, self.visualizer)
        df_stats = module.compute(self.df_articles, self.df_entities)
        self._save_dataframe(df_stats, "descriptive_stats")
        return module.results

    def _run_temporal(self) -> dict:
        module    = TemporalTrends(self.config, self.visualizer)
        df_trends = module.compute(self.df_articles)
        self._save_dataframe(df_trends, "temporal_trends")
        return module.results

    def _run_comparative(self) -> dict:
        module  = ComparativeAnalysis(self.config, self.visualizer)
        df_comp = module.compute(self.df_articles, self.df_entities)
        self._save_dataframe(df_comp, "comparative_analysis")
        return module.results

    def _run_clustering(self) -> dict:
        module      = ThematicClustering(self.config, self.visualizer)
        df_clusters = module.compute(self.df_articles)
        self._save_dataframe(df_clusters, "clusters")
        return module.results

    def _run_regression(self) -> dict:
        anomaly  = AnomalyDetector(self.config)
        df_clean = anomaly.remove_outliers(self.df_articles)
        module   = RegressionAnalysis(self.config, self.visualizer)
        module.compute(df_clean)
        return module.results