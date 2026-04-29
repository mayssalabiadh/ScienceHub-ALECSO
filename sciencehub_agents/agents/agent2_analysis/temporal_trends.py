"""
ScienceHub ALECSO — Agent 2 : Analyse des tendances temporelles
Séries temporelles 2016-2026, régressions, détection ruptures.
"""

from __future__ import annotations
import pandas as pd
import numpy as np
from scipy import stats
from loguru import logger
from .visualizer import Visualizer


class TemporalTrends:
    """
    Analyse les tendances temporelles du corpus sur 2016-2026.

    Stratégie :
        1. Régression linéaire simple (tendance globale)
        2. Régression polynomiale degré 2 (courbure)
        3. Détection ruptures (différences année-sur-année)
        4. Granularité adaptative selon densité
    """

    def __init__(self, config: dict, visualizer: Visualizer):
        self.config     = config
        self.visualizer = visualizer
        self.results    = {}
        self.cfg_temp   = config.get("temporal", {})

    def compute(self, df: pd.DataFrame) -> pd.DataFrame:
        logger.info("Tendances temporelles — démarrage")

        # Filtrer sur la période d'étude
        start = self.cfg_temp.get("start_year", 2016)
        end   = self.cfg_temp.get("end_year", 2026)
        df_period = df[df["publication_year"].notna() &
                       df["publication_year"].between(start, end)
                    ].copy()
        if df_period.empty:
            logger.warning(
            f"Aucun article dans la période {start}-{end} "
            f"(années disponibles: {sorted(df['publication_year'].dropna().unique().tolist())})"
        )
            return pd.DataFrame()
        df_annual = self._aggregate_annual(df_period)
        self._linear_trend(df_annual)
        self._topic_trends(df_period)
        self._arabic_growth_trend(df_annual)
        self._citation_trend(df_annual)
        self._detect_breakpoints(df_annual)

        self.visualizer.plot_temporal_trends(df_annual)

        logger.info("Tendances temporelles — terminé")
        return df_annual

    # -----------------------------------------------
    # Agrégation annuelle
    # -----------------------------------------------

    def _aggregate_annual(self, df: pd.DataFrame) -> pd.DataFrame:
        """Agrège par année avec granularité adaptative."""
        annual = (
            df.groupby("publication_year")
            .agg(
                total        = ("id", "count"),
                arabic        = ("is_arabic", "sum"),
                citation_mean = ("citation_count", "mean"),
                citation_sum  = ("citation_count", "sum"),
                authors_mean = ("num_authors", "mean"),
            )
            .reset_index()
        )
        annual["pct_arabic"]     = round(annual["arabic"] / annual["total"] * 100, 1)
        annual["citation_mean"]  = annual["citation_mean"].round(2)

        # Vérifier granularité adaptative
        min_size = self.cfg_temp.get("min_articles_per_year", 10)
        if (annual["total"] < min_size).any():
            logger.warning("Certaines années ont peu d'articles — agrégation recommandée")

        self.results["annual_summary"] = annual.to_dict(orient="records")
        return annual

    # -----------------------------------------------
    # Régression linéaire
    # -----------------------------------------------

    def _linear_trend(self, df_annual: pd.DataFrame) -> None:
        """
        Régression linéaire sur le nombre de publications par année.
        Retourne pente, R², p-value.
        """
        x = df_annual["publication_year"].values
        y = df_annual["total"].values

        if len(x) < 2:
            logger.warning(f"Régression linéaire ignorée : seulement {len(x)} point(s)")
            self.results["linear_trend"] = {"warning": "insufficient_points", "n": int(len(x))}
            return
    
        slope, intercept, r_value, p_value, std_err = stats.linregress(x, y)

        trend = {
            "slope"    : round(float(slope), 3),
            "intercept": round(float(intercept), 3),
            "r_squared": round(float(r_value ** 2), 4),
            "p_value"  : round(float(p_value), 6),
            "std_err"  : round(float(std_err), 3),
            "significant": bool(p_value < self.config["stats"]["significance_level"]),
            "interpretation": self._interpret_trend(slope, p_value),
        }
        self.results["linear_trend"] = trend
        logger.info(f"Tendance linéaire : pente={slope:.2f}, R²={r_value**2:.3f}, "
                    f"p={p_value:.4f}")

    def _interpret_trend(self, slope: float, p_value: float) -> str:
        alpha = self.config["stats"]["significance_level"]
        if p_value >= alpha:
            return "Pas de tendance significative"
        if slope > 0:
            return f"Croissance significative (+{slope:.1f} articles/an)"
        return f"Décroissance significative ({slope:.1f} articles/an)"

    # -----------------------------------------------
    # Tendances par topic
    # -----------------------------------------------

    def _topic_trends(self, df: pd.DataFrame) -> None:
        """Tendance de croissance par thématique principale."""
        topic_trends = {}

        for topic in df["primary_topic"].unique():
            df_t = df[df["primary_topic"] == topic]
            annual = df_t.groupby("publication_year")["id"].count().reset_index()
            annual.columns = ["year", "total"]

            if len(annual) < 3:
                continue

            x = annual["year"].values
            y = annual["total"].values
            slope, _, r_value, p_value, _ = stats.linregress(x, y)

            topic_trends[topic] = {
                "slope"      : round(float(slope), 3),
                "r_squared"  : round(float(r_value ** 2), 4),
                "p_value"    : round(float(p_value), 6),
                "significant": bool(p_value < self.config["stats"]["significance_level"]),
                "total"      : int(len(df_t)),
            }

        # Trier par pente décroissante (topics qui croissent le plus vite)
        topic_trends = dict(
            sorted(topic_trends.items(), key=lambda x: x[1]["slope"], reverse=True)
        )
        self.results["topic_trends"] = topic_trends
        self.visualizer.plot_topic_trends(df)

    # -----------------------------------------------
    # Croissance arabophones
    # -----------------------------------------------

    def _arabic_growth_trend(self, df_annual: pd.DataFrame) -> None:
        """Tendance de croissance de la recherche arabophone."""
        x = df_annual["publication_year"].values
        y = df_annual["citation_mean"].values 

        if len(x) < 2:
            logger.warning(f"Régression linéaire ignorée : seulement {len(x)} point(s)")
            self.results["linear_trend"] = {"warning": "insufficient_points", "n": int(len(x))}
            return
    
        slope, intercept, r_value, p_value, _ = stats.linregress(x, y)

        self.results["arabic_growth"] = {
            "slope"          : round(float(slope), 4),
            "r_squared"      : round(float(r_value ** 2), 4),
            "p_value"        : round(float(p_value), 6),
            "significant"    : bool(p_value < self.config["stats"]["significance_level"]),
            "interpretation" : (
                f"La part arabophone {'augmente' if slope > 0 else 'diminue'} "
                f"de {abs(slope):.2f}%/an"
            ),
        }

    # -----------------------------------------------
    # Tendance citations
    # -----------------------------------------------

    def _citation_trend(self, df_annual: pd.DataFrame) -> None:
        """Évolution du nombre moyen de citations par année."""
        x = df_annual["publication_year"].values
        y = df_annual["citation_mean"].values

        if len(x) < 2:
            logger.warning(f"Régression linéaire ignorée : seulement {len(x)} point(s)")
            self.results["linear_trend"] = {"warning": "insufficient_points", "n": int(len(x))}
            return
    
        slope, intercept, r_value, p_value, _ = stats.linregress(x, y)

        self.results["citation_trend"] = {
            "slope"    : round(float(slope), 4),
            "r_squared": round(float(r_value ** 2), 4),
            "p_value"  : round(float(p_value), 6),
            "significant": bool(p_value < self.config["stats"]["significance_level"]),
        }

    # -----------------------------------------------
    # Détection ruptures
    # -----------------------------------------------

    def _detect_breakpoints(self, df_annual: pd.DataFrame) -> None:
        """
        Détecte les années de rupture structurelle.
        Méthode : variation année-sur-année > 2 écarts-types.
        """
        df = df_annual.sort_values("publication_year").copy()
        df["yoy_change"] = df["total"].pct_change() * 100

        mean_change = df["yoy_change"].mean()
        std_change  = df["yoy_change"].std()
        threshold   = mean_change + 2 * std_change

        breakpoints = df[df["yoy_change"].abs() > threshold][
            ["publication_year", "total", "yoy_change"]
        ].to_dict(orient="records")

        self.results["breakpoints"] = breakpoints
        if breakpoints:
            years = [b["publication_year"] for b in breakpoints]
            logger.info(f"Ruptures détectées : {years}")