"""
ScienceHub ALECSO — Agent 2 : Statistiques descriptives
Analyses multi-dimensionnelles : distributions, moyennes, quantiles
par année, topic, région, source et types d'entités.
"""

from __future__ import annotations
import pandas as pd
import numpy as np
from loguru import logger
from .visualizer import Visualizer


class DescriptiveStats:
    """
    Calcule les statistiques descriptives complètes du corpus.
    """

    def __init__(self, config: dict, visualizer: Visualizer):
        self.config     = config
        self.visualizer = visualizer
        self.results    = {}

    def compute(self, df: pd.DataFrame, df_entities: pd.DataFrame) -> pd.DataFrame:
        """
        Point d'entrée principal.
        Retourne un DataFrame résumé et peuple self.results.
        """
        logger.info("Statistiques descriptives — démarrage")

        self._global_stats(df)
        self._by_year(df)
        self._by_topic(df)
        self._by_region(df)
        self._by_source(df)
        self._citation_distribution(df)
        self._entities_stats(df_entities)

        logger.info("Statistiques descriptives — terminé")
        return self._build_summary(df)

    # -----------------------------------------------
    # Stats globales
    # -----------------------------------------------

    def _global_stats(self, df: pd.DataFrame) -> None:
        # FIX: conversion sécurisée pour les types nullable Int64
        def safe_int(val, default=0):
            try:
                return int(val) if pd.notna(val) else default
            except (TypeError, ValueError):
                return default

        def safe_float(val, default=0.0):
            try:
                return round(float(val), 2) if pd.notna(val) else default
            except (TypeError, ValueError):
                return default

        stats = {
            "total_articles":      int(len(df)),
            "total_arabic":        int(df["is_arabic"].sum()),
            "total_international": int((~df["is_arabic"]).sum()),
            "pct_arabic":          safe_float(df["is_arabic"].mean() * 100),
            "year_min":            safe_int(df["publication_year"].min(), default=None),   # FIX
            "year_max":            safe_int(df["publication_year"].max(), default=None),   # FIX
            "unique_topics":       int(df["primary_topic"].nunique()),
            "unique_sources":      int(df["source"].nunique()),
            "citation_mean":       safe_float(df["citation_count"].mean()),
            "citation_median":     safe_float(df["citation_count"].median()),
            "citation_std":        safe_float(df["citation_count"].std()),
            "citation_max":        safe_int(df["citation_count"].max()),     # FIX
            "authors_mean":        safe_float(df["num_authors"].mean()),
        }
        self.results["global"] = stats
        logger.info(f"Global : {stats['total_articles']} articles, "
                    f"{stats['pct_arabic']}% arabophones")

    # -----------------------------------------------
    # Par année
    # -----------------------------------------------

    def _by_year(self, df: pd.DataFrame) -> None:
        """Distribution annuelle des publications."""
        by_year = (
            df.groupby("publication_year")
            .agg(
                total        = ("id", "count"),
                arabic       = ("is_arabic", "sum"),
                international= ("is_arabic", lambda x: (~x).sum()),
                citation_mean= ("citation_count", "mean"),
                citation_sum = ("citation_count", "sum"),
                authors_mean = ("num_authors", "mean"),
            )
            .reset_index()
        )
        by_year["pct_arabic"] = round(by_year["arabic"] / by_year["total"] * 100, 1)
        by_year["citation_mean"] = by_year["citation_mean"].round(2)

        self.results["by_year"] = by_year.to_dict(orient="records")

        # Visualisation
        self.visualizer.plot_publications_per_year(by_year)
        self.visualizer.plot_arabic_vs_international_trend(by_year)

    # -----------------------------------------------
    # Par topic
    # -----------------------------------------------

    def _by_topic(self, df: pd.DataFrame) -> None:
        """Distribution par thématique principale."""
        by_topic = (
            df.groupby("primary_topic")
            .agg(
                total        = ("id", "count"),
                arabic       = ("is_arabic", "sum"),
                citation_mean= ("citation_count", "mean"),
                citation_median=("citation_count","median"),
            )
            .reset_index()
            .sort_values("total", ascending=False)
        )
        by_topic["pct_arabic"]    = round(by_topic["arabic"] / by_topic["total"] * 100, 1)
        by_topic["citation_mean"] = by_topic["citation_mean"].round(2)

        self.results["by_topic"] = by_topic.to_dict(orient="records")
        self.visualizer.plot_topics_distribution(by_topic)

    # -----------------------------------------------
    # Par région
    # -----------------------------------------------

    def _by_region(self, df: pd.DataFrame) -> None:
        """Comparaison monde arabe vs international."""
        by_region = (
            df.groupby("region")
            .agg(
                total          = ("id", "count"),
                citation_mean  = ("citation_count", "mean"),
                citation_median= ("citation_count", "median"),
                citation_std   = ("citation_count", "std"),
                authors_mean   = ("num_authors", "mean"),
            )
            .reset_index()
        )
        by_region["citation_mean"]   = by_region["citation_mean"].round(2)
        by_region["citation_median"] = by_region["citation_median"].round(2)

        self.results["by_region"] = by_region.to_dict(orient="records")
        self.visualizer.plot_region_comparison(by_region)

    # -----------------------------------------------
    # Par source
    # -----------------------------------------------

    def _by_source(self, df: pd.DataFrame) -> None:
        """Distribution par source (arXiv, ACL, etc.)."""
        by_source = (
            df.groupby("source")
            .agg(
                total        = ("id", "count"),
                arabic       = ("is_arabic", "sum"),
                citation_mean= ("citation_count", "mean"),
            )
            .reset_index()
            .sort_values("total", ascending=False)
        )
        by_source["pct_arabic"]    = round(by_source["arabic"] / by_source["total"] * 100, 1)
        by_source["citation_mean"] = by_source["citation_mean"].round(2)

        self.results["by_source"] = by_source.to_dict(orient="records")
        self.visualizer.plot_source_distribution(by_source)

    # -----------------------------------------------
    # Distribution citations
    # -----------------------------------------------

    def _citation_distribution(self, df: pd.DataFrame) -> None:
        """Distribution détaillée des citations avec quantiles."""
        citations = df["citation_count"].dropna()
        dist = {
            "mean"   : round(float(citations.mean()), 2),
            "median" : round(float(citations.median()), 2),
            "std"    : round(float(citations.std()), 2),
            "q25"    : round(float(citations.quantile(0.25)), 2),
            "q75"    : round(float(citations.quantile(0.75)), 2),
            "q90"    : round(float(citations.quantile(0.90)), 2),
            "q99"    : round(float(citations.quantile(0.99)), 2),
            "max"    : round(float(citations.max()), 2),
            "zero_pct": round((citations == 0).mean() * 100, 1),
        }
        self.results["citation_distribution"] = dist
        self.visualizer.plot_citation_distribution(df)

    # -----------------------------------------------
    # Stats entités (Agent 1)
    # -----------------------------------------------

    def _entities_stats(self, df_entities: pd.DataFrame) -> None:
        """Statistiques sur les entités extraites par l'Agent 1."""
        if df_entities is None or df_entities.empty:
            logger.warning("df_entities vide — stats entités ignorées")
            return

        by_type = (
            df_entities.groupby("entity_type")
            .agg(
                total          = ("normalized_text", "count"),
                unique         = ("normalized_text", "nunique"),
                confidence_mean= ("confidence", "mean"),
            )
            .reset_index()
            .sort_values("total", ascending=False)
        )
        by_type["confidence_mean"] = by_type["confidence_mean"].round(3)

        # Top entités par type
        top_entities = {}
        for etype in df_entities["entity_type"].unique():
            top = (
                df_entities[df_entities["entity_type"] == etype]
                ["normalized_text"]
                .value_counts()
                .head(10)
                .to_dict()
            )
            top_entities[etype] = top

        self.results["entities"] = {
            "by_type"     : by_type.to_dict(orient="records"),
            "top_entities": top_entities,
            "total"       : int(len(df_entities)),
        }
        self.visualizer.plot_entities_distribution(by_type)

    # -----------------------------------------------
    # DataFrame résumé
    # -----------------------------------------------

    def _build_summary(self, df: pd.DataFrame) -> pd.DataFrame:
        """Construit un DataFrame résumé exportable en CSV."""
        summary = (
            df.groupby(["publication_year", "region", "primary_topic"])
            .agg(
                total        = ("id", "count"),
                citation_mean= ("citation_count", "mean"),
                authors_mean = ("num_authors", "mean"),
            )
            .reset_index()
        )
        summary["citation_mean"] = summary["citation_mean"].round(2)
        summary["authors_mean"]  = summary["authors_mean"].round(2)
        return summary