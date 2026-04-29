"""
ScienceHub ALECSO — Agent 2 : Analyse comparative
Monde arabe vs International — tests statistiques paramétriques/non-paramétriques
avec estimation tailles d'effet.
"""

from __future__ import annotations
import pandas as pd
import numpy as np
from scipy import stats
from loguru import logger
from .visualizer import Visualizer


class ComparativeAnalysis:
    """
    Compare les publications arabophones vs internationales.

    Stratégie automatique :
        1. Test normalité Shapiro-Wilk sur chaque groupe
        2. Si normal → t-test (2 groupes) ou ANOVA (3+)
        3. Si non normal → Mann-Whitney U (2 groupes) ou Kruskal-Wallis (3+)
        4. Taille d'effet → Cohen's d (paramétrique) ou Cliff's delta (non-param)
    """

    def __init__(self, config: dict, visualizer: Visualizer):
        self.config     = config
        self.visualizer = visualizer
        self.results    = {}
        self.alpha      = config["stats"]["significance_level"]

    def compute(self, df: pd.DataFrame, df_entities: pd.DataFrame) -> pd.DataFrame:
        logger.info("Analyse comparative — démarrage")

        self._compare_citations(df)
        self._compare_authors(df)
        self._compare_topics(df)
        self._compare_entities(df, df_entities)
        self._compare_by_year(df)

        self.visualizer.plot_comparative(df)

        logger.info("Analyse comparative — terminé")
        return self._build_summary(df)

    # -----------------------------------------------
    # Test statistique automatique
    # -----------------------------------------------

    def _auto_test(self, group_a: pd.Series, group_b: pd.Series,
                   label: str) -> dict:
        """
        Choisit et applique automatiquement le bon test statistique.
        Retourne un dict avec test utilisé, statistique, p-value, taille d'effet.
        """
        a = group_a.dropna().values
        b = group_b.dropna().values

        min_size = self.config["stats"]["min_group_size"]
        if len(a) < min_size or len(b) < min_size:
            logger.warning(f"{label} : groupes trop petits ({len(a)}, {len(b)})")
            return {"error": "groupes trop petits", "label": label}

        # Test normalité Shapiro-Wilk (sur max 5000 échantillons)
        sample_a = a[:5000] if len(a) > 5000 else a
        sample_b = b[:5000] if len(b) > 5000 else b

        _, p_norm_a = stats.shapiro(sample_a)
        _, p_norm_b = stats.shapiro(sample_b)
        normal = (p_norm_a > self.alpha) and (p_norm_b > self.alpha)

        if normal:
            # t-test paramétrique
            stat, p_value = stats.ttest_ind(a, b)
            test_name = "t-test (Welch)"
            effect    = self._cohens_d(a, b)
            effect_name = "Cohen's d"
        else:
            # Mann-Whitney U non paramétrique
            stat, p_value = stats.mannwhitneyu(a, b, alternative="two-sided")
            test_name = "Mann-Whitney U"
            effect    = self._cliffs_delta(a, b)
            effect_name = "Cliff's delta"

        effect_interp = self._interpret_effect(effect, effect_name)

        result = {
            "label"            : label,
            "n_arabic"         : int(len(a)),
            "n_international"  : int(len(b)),
            "normal_a"         : bool(p_norm_a > self.alpha),
            "normal_b"         : bool(p_norm_b > self.alpha),
            "test_used"        : test_name,
            "statistic"        : round(float(stat), 4),
            "p_value"          : round(float(p_value), 6),
            "significant"      : bool(p_value < self.alpha),
            "effect_size"      : round(float(effect), 4),
            "effect_name"      : effect_name,
            "effect_interp"    : effect_interp,
            "mean_arabic"      : round(float(np.mean(a)), 3),
            "mean_international": round(float(np.mean(b)), 3),
            "median_arabic"    : round(float(np.median(a)), 3),
            "median_international": round(float(np.median(b)), 3),
        }

        logger.info(
            f"{label} : {test_name}, p={p_value:.4f}, "
            f"{effect_name}={effect:.3f} ({effect_interp})"
        )
        return result

    # -----------------------------------------------
    # Tailles d'effet
    # -----------------------------------------------

    def _cohens_d(self, a: np.ndarray, b: np.ndarray) -> float:
        """Cohen's d pour distributions normales."""
        pooled_std = np.sqrt(
            ((len(a) - 1) * np.std(a, ddof=1) ** 2 +
             (len(b) - 1) * np.std(b, ddof=1) ** 2)
            / (len(a) + len(b) - 2)
        )
        return (np.mean(a) - np.mean(b)) / pooled_std if pooled_std > 0 else 0.0

    def _cliffs_delta(self, a: np.ndarray, b: np.ndarray) -> float:
        """Cliff's delta pour distributions non normales."""
        greater = sum(ai > bi for ai in a for bi in b)
        less    = sum(ai < bi for ai in a for bi in b)
        return (greater - less) / (len(a) * len(b))

    def _interpret_effect(self, effect: float, effect_name: str) -> str:
        """Interprétation verbale de la taille d'effet."""
        thresholds = self.config["stats"]["effect_size"]
        abs_e = abs(effect)
        if abs_e < thresholds["small"]:
            size = "négligeable"
        elif abs_e < thresholds["medium"]:
            size = "petit"
        elif abs_e < thresholds["large"]:
            size = "moyen"
        else:
            size = "large"
        direction = "arabe > international" if effect > 0 else "international > arabe"
        return f"Effet {size} ({direction})"

    # -----------------------------------------------
    # Comparaisons
    # -----------------------------------------------

    def _compare_citations(self, df: pd.DataFrame) -> None:
        arabic = df[df["is_arabic"]]["citation_count"]
        intl   = df[~df["is_arabic"]]["citation_count"]

        # FIX: si un groupe est vide, ne pas lancer le test
        if len(arabic) == 0 or len(intl) == 0:
            logger.warning(
                f"Comparaison citations impossible : "
                f"arabe={len(arabic)}, international={len(intl)} — "
                f"sous-ensemble trop homogène"
            )
            self.results["citations"] = {
                "error": "groupe_vide",
                "n_arabic": int(len(arabic)),
                "n_international": int(len(intl)),
            }
            return

        self.results["citations"] = self._auto_test(arabic, intl, "Citations")
        self.visualizer.plot_citation_boxplot(df)


    def _compare_authors(self, df: pd.DataFrame) -> None:
        arabic = df[df["is_arabic"]]["num_authors"]
        intl   = df[~df["is_arabic"]]["num_authors"]

        # FIX: même guard
        if len(arabic) == 0 or len(intl) == 0:
            logger.warning(f"Comparaison auteurs impossible : arabe={len(arabic)}, international={len(intl)}")
            self.results["num_authors"] = {"error": "groupe_vide"}
            return

        self.results["num_authors"] = self._auto_test(arabic, intl, "Nombre auteurs")


    def _compare_topics(self, df: pd.DataFrame) -> None:
        # FIX: vérifier que la table de contingence n'est pas vide
        if df["primary_topic"].nunique() < 2 or df["region"].nunique() < 2:
            logger.warning("Chi2 impossible : moins de 2 topics ou régions distincts")
            self.results["topics_chi2"] = {"error": "contingence_insuffisante"}
            return

        contingency = pd.crosstab(df["primary_topic"], df["region"])
        if contingency.size == 0:
            self.results["topics_chi2"] = {"error": "table_vide"}
            return

        chi2, p_value, dof, _ = stats.chi2_contingency(contingency)
        self.results["topics_chi2"] = {
            "test":       "Chi-2",
            "chi2":       round(float(chi2), 4),
            "p_value":    round(float(p_value), 6),
            "dof":        int(dof),
            "significant": bool(p_value < self.alpha),
        }
        self.visualizer.plot_topics_by_region(df)

    def _compare_entities(self, df: pd.DataFrame,
                          df_entities: pd.DataFrame) -> None:
        """Compare la richesse en entités par région."""
        if df_entities is None or df_entities.empty:
            return

        entities_per_article = (
            df_entities.groupby("article_id")["entity_type"]
            .count()
            .reset_index()
            .rename(columns={"entity_type": "entity_count"})
        )
        df_merged = df.merge(entities_per_article, left_on="id",
                             right_on="article_id", how="left")
        df_merged["entity_count"] = df_merged["entity_count"].fillna(0)

        arabic = df_merged[df_merged["is_arabic"]]["entity_count"]
        intl   = df_merged[~df_merged["is_arabic"]]["entity_count"]
        self.results["entities"] = self._auto_test(arabic, intl, "Entités/article")

    def _compare_by_year(self, df: pd.DataFrame) -> None:
        """Évolution annuelle de l'écart arabe/international."""
        annual = (
            df.groupby(["publication_year", "region"])
            .agg(
                total        = ("id", "count"),
                citation_mean= ("citation_count", "mean"),
            )
            .reset_index()
        )
        self.results["annual_by_region"] = annual.to_dict(orient="records")
        self.visualizer.plot_annual_gap(annual)

    # -----------------------------------------------
    # DataFrame résumé
    # -----------------------------------------------

    def _build_summary(self, df: pd.DataFrame) -> pd.DataFrame:
        return (
            df.groupby(["region", "primary_topic"])
            .agg(
                total        = ("id", "count"),
                citation_mean= ("citation_count", "mean"),
                authors_mean = ("num_authors", "mean"),
            )
            .reset_index()
        )