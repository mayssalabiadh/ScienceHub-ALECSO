"""
ScienceHub ALECSO — Agent 2 : Régression et modélisation explicative
Sélection stepwise AIC, diagnostics, facteurs d'impact citations.
"""

from __future__ import annotations
import pickle
from pathlib import Path

import pandas as pd
import numpy as np
from loguru import logger
import statsmodels.api as sm
import statsmodels.formula.api as smf
from sklearn.preprocessing import LabelEncoder
from .visualizer import Visualizer


class RegressionAnalysis:
    """
    Modélisation explicative de l'impact (citations).

    Pipeline :
        1. Préparation features (encodage catégories)
        2. Sélection stepwise AIC automatique
        3. Régression OLS finale
        4. Diagnostics : R², coefficients, p-values, résidus
        5. Régression log (citations souvent log-normales)
    """

    def __init__(self, config: dict, visualizer: Visualizer):
        self.config     = config
        self.visualizer = visualizer
        self.results    = {}
        self.cfg        = config.get("regression", {})
        self.models_dir = Path(config["outputs"]["models_dir"])

    def compute(self, df: pd.DataFrame) -> None:
        logger.info("Régression — démarrage")

        df_reg = self._prepare_features(df)

        if df_reg is None or len(df_reg) < 50:
            logger.warning("Données insuffisantes pour régression")
            return

        # Régression sur citations brutes
        self._run_ols(df_reg, target="citation_count", label="ols_citations")

        # Régression log (plus robuste aux outliers)
        df_reg["log_citations"] = np.log1p(df_reg["citation_count"])
        self._run_ols(df_reg, target="log_citations", label="ols_log_citations")

        logger.info("Régression — terminé")

    # -----------------------------------------------
    # Préparation features
    # -----------------------------------------------

    def _prepare_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Encode les variables catégorielles et prépare le DataFrame.
        """
        features = self.cfg.get("features", [])
        target   = self.cfg.get("target", "citation_count")

        # Colonnes nécessaires
        needed = features + [target, "id"]
        available = [c for c in needed if c in df.columns]
        df_reg = df[available].copy().dropna(subset=[target])

        # Encoder les catégories
        le = LabelEncoder()
        for col in ["primary_topic", "source", "language"]:
            if col in df_reg.columns:
                df_reg[col + "_enc"] = le.fit_transform(
                    df_reg[col].astype(str)
                )

        # is_arabic_focused → int
        if "is_arabic" in df_reg.columns:
            df_reg["is_arabic"] = df_reg["is_arabic"].astype(int)

        logger.info(f"Features préparées : {len(df_reg)} articles")
        return df_reg

    # -----------------------------------------------
    # Sélection stepwise AIC
    # -----------------------------------------------

    def _stepwise_aic(self, df: pd.DataFrame, target: str,
                      candidates: list[str]) -> list[str]:
        """
        Sélection forward stepwise par AIC.
        Ajoute itérativement la feature qui améliore le plus l'AIC.
        """
        threshold = self.cfg.get("aic_improvement_threshold", 2.0)
        selected  = []
        best_aic  = np.inf

        logger.info("Sélection stepwise AIC...")

        while candidates:
            improvements = []
            for feat in candidates:
                trial = selected + [feat]
                try:
                    X = sm.add_constant(df[trial])
                    y = df[target]
                    model = sm.OLS(y, X).fit()
                    improvements.append((feat, model.aic))
                except Exception:
                    continue

            if not improvements:
                break

            # Feature avec meilleur AIC
            best_feat, best_trial_aic = min(improvements, key=lambda x: x[1])

            if best_aic - best_trial_aic > threshold:
                selected.append(best_feat)
                candidates.remove(best_feat)
                best_aic = best_trial_aic
                logger.debug(f"  + {best_feat} (AIC={best_trial_aic:.1f})")
            else:
                break

        logger.info(f"Features sélectionnées : {selected}")
        return selected

    # -----------------------------------------------
    # Régression OLS
    # -----------------------------------------------

    def _run_ols(self, df: pd.DataFrame, target: str, label: str) -> None:
        """
        Lance la régression OLS avec sélection AIC.
        Sauvegarde le modèle et les diagnostics.
        """
        # Candidats numériques disponibles
        numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
        candidates = [c for c in numeric_cols
                      if c not in [target, "id", "article_id"]]

        if not candidates:
            logger.warning("Aucun candidat numérique pour régression")
            return

        # Sélection features
        selected = self._stepwise_aic(df, target, candidates.copy())

        if not selected:
            logger.warning("Aucune feature sélectionnée par AIC")
            return

        # Modèle final
        X = sm.add_constant(df[selected])
        y = df[target]
        model = sm.OLS(y, X).fit()

        # Diagnostics
        diagnostics = {
            "label"        : label,
            "n_obs"        : int(model.nobs),
            "r_squared"    : round(float(model.rsquared), 4),
            "r_squared_adj": round(float(model.rsquared_adj), 4),
            "aic"          : round(float(model.aic), 2),
            "bic"          : round(float(model.bic), 2),
            "f_statistic"  : round(float(model.fvalue), 4),
            "f_pvalue"     : round(float(model.f_pvalue), 6),
            "features_selected": selected,
            "coefficients" : {},
        }

        for feat in model.params.index:
            diagnostics["coefficients"][feat] = {
                "coef"   : round(float(model.params[feat]), 6),
                "pvalue" : round(float(model.pvalues[feat]), 6),
                "significant": bool(model.pvalues[feat] < 0.05),
            }

        self.results[label] = diagnostics

        logger.info(
            f"{label} : R²={model.rsquared:.3f}, "
            f"AIC={model.aic:.1f}, features={selected}"
        )

        # Sauvegarder modèle
        path = self.models_dir / f"{label}.pkl"
        with open(path, "wb") as f:
            pickle.dump(model, f)

        # Visualisations diagnostics
        self.visualizer.plot_regression_diagnostics(model, label)