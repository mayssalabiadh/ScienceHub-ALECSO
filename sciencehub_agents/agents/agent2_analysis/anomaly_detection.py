"""
ScienceHub ALECSO — Agent 2 : Détection d'anomalies
Outliers citations via IQR + Cook's distance pour régressions.
"""

from __future__ import annotations
import pandas as pd
import numpy as np
from loguru import logger


class AnomalyDetector:
    """
    Détecte et gère les valeurs aberrantes.

    Méthodes :
        - IQR × 3 pour les citations (avant analyses descriptives)
        - Cook's distance > 4/n pour les régressions
    """

    def __init__(self, config: dict):
        self.config = config
        self.cfg    = config.get("outliers", {})
        self.results = {}

    def remove_outliers(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Identifie et retire les outliers citations via IQR.
        Conserve les outliers légitimes (articles très cités).
        """
        col = "citations_count"
        if col not in df.columns:
            return df

        multiplier = self.cfg.get("iqr_multiplier", 3.0)
        q1  = df[col].quantile(0.25)
        q3  = df[col].quantile(0.75)
        iqr = q3 - q1
        upper_bound = q3 + multiplier * iqr

        outliers = df[df[col] > upper_bound]
        df_clean = df[df[col] <= upper_bound].copy()

        self.results["iqr_outliers"] = {
            "n_outliers"  : int(len(outliers)),
            "upper_bound" : round(float(upper_bound), 2),
            "max_removed" : round(float(outliers[col].max()), 2)
                            if not outliers.empty else 0,
            "pct_removed" : round(len(outliers) / len(df) * 100, 2),
        }

        logger.info(
            f"Outliers citations retirés : {len(outliers)} "
            f"(>{upper_bound:.0f} citations)"
        )
        return df_clean

    def cooks_distance(self, model) -> pd.Series:
        """
        Calcule la distance de Cook pour un modèle OLS statsmodels.
        Retourne une Series avec True pour les outliers influents.
        """
        try:
            influence = model.get_influence()
            cooks_d   = influence.cooks_distance[0]
            threshold = 4 / model.nobs
            outliers  = pd.Series(cooks_d > threshold)

            n_outliers = int(outliers.sum())
            self.results["cooks_distance"] = {
                "n_influential": n_outliers,
                "threshold"    : round(float(threshold), 6),
                "pct_influential": round(n_outliers / model.nobs * 100, 2),
            }
            logger.info(
                f"Cook's distance : {n_outliers} points influents "
                f"(seuil={threshold:.5f})"
            )
            return outliers

        except Exception as e:
            logger.warning(f"Cook's distance erreur : {e}")
            return pd.Series(dtype=bool)