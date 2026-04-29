"""
ScienceHub ALECSO — Agent 2 : Visualisations scientifiques
Génération graphiques PNG 300dpi + SVG — style académique.
"""

from __future__ import annotations
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")  # mode non-interactif (pas d'écran requis)
import matplotlib.pyplot as plt
import seaborn as sns
from loguru import logger


class Visualizer:
    """
    Centralise toutes les visualisations de l'Agent 2.
    Principe Tufte : maximiser le ratio data-ink.
    """

    def __init__(self, config: dict):
        self.config    = config
        self.cfg_viz   = config.get("visualization", {})
        self.figures_dir = Path(config["outputs"]["figures_dir"])
        self._setup_style()

    def _setup_style(self) -> None:
        style = self.cfg_viz.get("style", "seaborn-v0_8-whitegrid")
        try:
            plt.style.use(style)
        except Exception:
            plt.style.use("seaborn-v0_8-whitegrid")
        sns.set_palette(self.cfg_viz.get("palette", "husl"))

    def _save(self, fig: plt.Figure, filename: str) -> None:
        """Sauvegarde en PNG 300dpi et SVG."""
        dpi     = self.cfg_viz.get("dpi", 300)
        formats = self.cfg_viz.get("export_formats", ["png", "svg"])
        for fmt in formats:
            path = self.figures_dir / f"{filename}.{fmt}"
            fig.savefig(path, dpi=dpi, bbox_inches="tight",
                        facecolor="white")
        plt.close(fig)
        logger.info(f"Figure sauvegardée : {filename}")

    def _fig(self, size_key: str = "figsize_default") -> tuple:
        """Crée une figure avec la taille configurée."""
        size = self.cfg_viz.get(size_key, [12, 7])
        fig, ax = plt.subplots(figsize=size)
        return fig, ax

    # -----------------------------------------------
    # Descriptive stats
    # -----------------------------------------------

    def plot_publications_per_year(self, df: pd.DataFrame) -> None:
        fig, ax = self._fig()
        ax.bar(df["publication_year"], df["total"],
               color=sns.color_palette("husl")[0], alpha=0.85)
        ax.set_xlabel("Année", fontsize=12)
        ax.set_ylabel("Nombre de publications", fontsize=12)
        ax.set_title("Évolution annuelle des publications (2016–2026)",
                     fontsize=14, fontweight="bold")
        ax.tick_params(axis="x", rotation=45)
        self._save(fig, "publications_per_year")

    def plot_arabic_vs_international_trend(self, df: pd.DataFrame) -> None:
        fig, ax = self._fig("figsize_wide")
        ax.plot(df["publication_year"], df["arabic"],
                marker="o", label="Monde arabe", linewidth=2)
        ax.plot(df["publication_year"], df["international"],
                marker="s", label="International", linewidth=2)
        ax.set_xlabel("Année", fontsize=12)
        ax.set_ylabel("Nombre de publications", fontsize=12)
        ax.set_title("Publications : Monde arabe vs International",
                     fontsize=14, fontweight="bold")
        ax.legend(fontsize=11)
        self._save(fig, "arabic_vs_international_trend")

    def plot_topics_distribution(self, df: pd.DataFrame) -> None:
        fig, ax = self._fig("figsize_wide")
        df_sorted = df.sort_values("total", ascending=True)
        ax.barh(df_sorted["primary_topic"], df_sorted["total"],
                color=sns.color_palette("husl", len(df_sorted)))
        ax.set_xlabel("Nombre d'articles", fontsize=12)
        ax.set_title("Distribution par thématique principale",
                     fontsize=14, fontweight="bold")
        plt.tight_layout()
        self._save(fig, "topics_distribution")

    def plot_region_comparison(self, df: pd.DataFrame) -> None:
        fig, axes = plt.subplots(1, 2, figsize=(14, 6))
        metrics = [
            ("total", "Nombre d'articles"),
            ("citation_mean", "Citations moyennes"),
        ]
        for ax, (metric, label) in zip(axes, metrics):
            colors = sns.color_palette("husl", len(df))
            ax.bar(df["region"], df[metric], color=colors, alpha=0.85)
            ax.set_ylabel(label, fontsize=11)
            ax.set_title(label, fontsize=12, fontweight="bold")
        fig.suptitle("Comparaison Monde arabe vs International",
                     fontsize=14, fontweight="bold")
        plt.tight_layout()
        self._save(fig, "region_comparison")

    def plot_source_distribution(self, df: pd.DataFrame) -> None:
        fig, ax = self._fig()
        df_sorted = df.sort_values("total", ascending=False).head(10)
        ax.bar(df_sorted["source"], df_sorted["total"],
               color=sns.color_palette("husl", len(df_sorted)))
        ax.set_xlabel("Source", fontsize=12)
        ax.set_ylabel("Nombre d'articles", fontsize=12)
        ax.set_title("Distribution par source", fontsize=14, fontweight="bold")
        ax.tick_params(axis="x", rotation=45)
        plt.tight_layout()
        self._save(fig, "source_distribution")

    def plot_citation_distribution(self, df: pd.DataFrame) -> None:
        fig, axes = plt.subplots(1, 2, figsize=(14, 6))
        citations = df["citation_count"].dropna()

        # Histogramme
        axes[0].hist(citations[citations <= citations.quantile(0.95)],
                     bins=50, color=sns.color_palette("husl")[0], alpha=0.8)
        axes[0].set_xlabel("Citations", fontsize=11)
        axes[0].set_ylabel("Fréquence", fontsize=11)
        axes[0].set_title("Distribution des citations (95e percentile)",
                          fontsize=12, fontweight="bold")

        # Log scale
        log_cit = np.log1p(citations)
        axes[1].hist(log_cit, bins=50,
                     color=sns.color_palette("husl")[1], alpha=0.8)
        axes[1].set_xlabel("log(1 + citations)", fontsize=11)
        axes[1].set_title("Distribution log-citations",
                          fontsize=12, fontweight="bold")

        plt.tight_layout()
        self._save(fig, "citation_distribution")

    def plot_entities_distribution(self, df: pd.DataFrame) -> None:
        fig, ax = self._fig()
        ax.bar(df["entity_type"], df["total"],
               color=sns.color_palette("husl", len(df)))
        ax.set_xlabel("Type d'entité", fontsize=12)
        ax.set_ylabel("Nombre d'entités", fontsize=12)
        ax.set_title("Distribution des entités extraites (Agent 1)",
                     fontsize=14, fontweight="bold")
        self._save(fig, "entities_distribution")

    # -----------------------------------------------
    # Temporal trends
    # -----------------------------------------------

    def plot_temporal_trends(self, df: pd.DataFrame) -> None:
        fig, axes = plt.subplots(2, 2, figsize=(16, 12))

        # Publications par année
        axes[0,0].plot(df["publication_year"], df["total"],
                       marker="o", color="steelblue", linewidth=2)
        axes[0,0].set_title("Publications par année", fontweight="bold")
        axes[0,0].set_xlabel("Année")
        axes[0,0].set_ylabel("Nombre")

        # % arabophones
        axes[0,1].plot(df["publication_year"], df["pct_arabic"],
                       marker="s", color="coral", linewidth=2)
        axes[0,1].set_title("Part arabophones (%)", fontweight="bold")
        axes[0,1].set_xlabel("Année")
        axes[0,1].set_ylabel("%")

        # Citations moyennes
        axes[1,0].plot(df["publication_year"], df["citation_mean"],
                       marker="^", color="green", linewidth=2)
        axes[1,0].set_title("Citations moyennes", fontweight="bold")
        axes[1,0].set_xlabel("Année")
        axes[1,0].set_ylabel("Citations")

        # Arabes vs International
        axes[1,1].bar(df["publication_year"], df["arabic"],
                      label="Monde arabe", alpha=0.7)
        axes[1,1].bar(df["publication_year"], df["total"] - df["arabic"],
              bottom=df["arabic"], label="International", alpha=0.7)
        axes[1,1].set_title("Arabes vs International (stacked)",
                            fontweight="bold")
        axes[1,1].set_xlabel("Année")
        axes[1,1].legend()

        fig.suptitle("Tendances temporelles 2016–2026",
                     fontsize=16, fontweight="bold")
        plt.tight_layout()
        self._save(fig, "temporal_trends_overview")

    def plot_topic_trends(self, df: pd.DataFrame) -> None:
        topics = df["primary_topic"].value_counts().head(5).index
        fig, ax = self._fig("figsize_wide")
        for topic in topics:
            annual = (
                df[df["primary_topic"] == topic]
                .groupby("publication_year")["id"].count()
            )
            ax.plot(annual.index, annual.values,
                    marker="o", label=topic, linewidth=2)
        ax.set_xlabel("Année", fontsize=12)
        ax.set_ylabel("Publications", fontsize=12)
        ax.set_title("Évolution des 5 thématiques principales",
                     fontsize=14, fontweight="bold")
        ax.legend(fontsize=9, loc="upper left")
        self._save(fig, "topic_trends")

    # -----------------------------------------------
    # Comparative
    # -----------------------------------------------

    def plot_comparative(self, df: pd.DataFrame) -> None:
        fig, axes = plt.subplots(1, 2, figsize=(14, 6))

        # Boxplot citations
        sns.boxplot(data=df, x="region", y="citation_count",
                    hue="region", legend=False,        # ← ajout
                    ax=axes[0], palette="husl",
                    showfliers=False)
        axes[0].set_title("Citations par région", fontweight="bold")
        axes[0].set_xlabel("")
        axes[0].set_ylabel("Citations")

        # Boxplot auteurs
        sns.boxplot(data=df, x="region", y="num_authors",
                    hue="region", legend=False,        # ← ajout
                    ax=axes[1], palette="husl",
                    showfliers=False)
        axes[1].set_title("Nombre d'auteurs par région", fontweight="bold")
        axes[1].set_xlabel("")
        axes[1].set_ylabel("Auteurs")

        fig.suptitle("Comparaison statistique Monde arabe vs International",
                    fontsize=14, fontweight="bold")
        plt.tight_layout()
        self._save(fig, "comparative_overview")

    def plot_citation_boxplot(self, df: pd.DataFrame) -> None:
        fig, ax = self._fig()
        sns.violinplot(data=df, x="region", y="citation_count",
                    hue="region", legend=False,        # ← ajout
                    ax=ax, palette="husl", inner="box",
                    cut=0)
        ax.set_title("Distribution des citations par région",
                    fontsize=14, fontweight="bold")
        ax.set_ylabel("Citations")
        ax.set_xlabel("")
        self._save(fig, "citation_violin_region")

    def plot_topics_by_region(self, df: pd.DataFrame) -> None:
        pivot = pd.crosstab(df["primary_topic"], df["region"],
                            normalize="index") * 100
        fig, ax = self._fig("figsize_wide")
        pivot.plot(kind="barh", ax=ax,
                   color=sns.color_palette("husl", 2))
        ax.set_xlabel("% articles", fontsize=12)
        ax.set_title("Distribution thématique par région (%)",
                     fontsize=14, fontweight="bold")
        ax.legend(title="Région", fontsize=10)
        plt.tight_layout()
        self._save(fig, "topics_by_region")

    def plot_annual_gap(self, df: pd.DataFrame) -> None:
        fig, ax = self._fig("figsize_wide")
        for region in df["region"].unique():
            sub = df[df["region"] == region]
            ax.plot(sub["publication_year"], sub["citation_mean"],
                    marker="o", label=region, linewidth=2)
        ax.set_xlabel("Année", fontsize=12)
        ax.set_ylabel("Citations moyennes", fontsize=12)
        ax.set_title("Évolution de l'écart de citations par région",
                     fontsize=14, fontweight="bold")
        ax.legend(fontsize=11)
        self._save(fig, "annual_citation_gap")

    # -----------------------------------------------
    # Clustering
    # -----------------------------------------------

    def plot_elbow_silhouette(self, scores: list[dict]) -> None:
        fig, axes = plt.subplots(1, 2, figsize=(14, 6))
        k_vals = [s["k"] for s in scores]

        # Coude WCSS
        axes[0].plot(k_vals, [s["wcss"] for s in scores],
                     marker="o", color="steelblue", linewidth=2)
        axes[0].set_xlabel("K", fontsize=12)
        axes[0].set_ylabel("WCSS (inertie)", fontsize=12)
        axes[0].set_title("Méthode du coude", fontsize=13, fontweight="bold")

        # Silhouette
        axes[1].plot(k_vals, [s["silhouette"] for s in scores],
                     marker="s", color="coral", linewidth=2)
        axes[1].set_xlabel("K", fontsize=12)
        axes[1].set_ylabel("Score silhouette", fontsize=12)
        axes[1].set_title("Score silhouette par K",
                          fontsize=13, fontweight="bold")

        fig.suptitle("Sélection du nombre optimal de clusters",
                     fontsize=14, fontweight="bold")
        plt.tight_layout()
        self._save(fig, "elbow_silhouette")

    def plot_clusters(self, embeddings: np.ndarray,
                      labels: np.ndarray,
                      cluster_info: list[dict]) -> None:
        """Visualisation 2D des clusters via PCA."""
        from sklearn.decomposition import PCA

        pca = PCA(n_components=2, random_state=42)
        coords = pca.fit_transform(embeddings)

        fig, ax = self._fig("figsize_square")
        palette = sns.color_palette("husl", len(set(labels)))

        for i, cid in enumerate(sorted(set(labels))):
            if cid == -1:
                continue
            mask = labels == cid
            info = next((c for c in cluster_info
                         if c["cluster_id"] == cid), {})
            label = f"C{cid}: {info.get('top_topic', '')[:20]}"
            ax.scatter(coords[mask, 0], coords[mask, 1],
                       c=[palette[i]], label=label,
                       alpha=0.6, s=10)

        ax.set_title("Clusters thématiques (PCA 2D)",
                     fontsize=14, fontweight="bold")
        ax.legend(fontsize=8, loc="best", markerscale=2)
        ax.set_xlabel(f"PC1 ({pca.explained_variance_ratio_[0]*100:.1f}%)")
        ax.set_ylabel(f"PC2 ({pca.explained_variance_ratio_[1]*100:.1f}%)")
        self._save(fig, "clusters_pca")

    # -----------------------------------------------
    # Régression
    # -----------------------------------------------

    def plot_regression_diagnostics(self, model, label: str) -> None:
        """4 graphiques diagnostics OLS standard."""
        fig, axes = plt.subplots(2, 2, figsize=(14, 10))

        fitted   = model.fittedvalues
        residuals = model.resid

        # Résidus vs fitted
        axes[0,0].scatter(fitted, residuals, alpha=0.3, s=5)
        axes[0,0].axhline(0, color="red", linewidth=1)
        axes[0,0].set_xlabel("Valeurs ajustées")
        axes[0,0].set_ylabel("Résidus")
        axes[0,0].set_title("Résidus vs Valeurs ajustées", fontweight="bold")

        # Q-Q plot
        from scipy import stats as scipy_stats
        scipy_stats.probplot(residuals, dist="norm", plot=axes[0,1])
        axes[0,1].set_title("Q-Q Plot (normalité résidus)", fontweight="bold")

        # Histogramme résidus
        axes[1,0].hist(residuals, bins=50, color="steelblue", alpha=0.8)
        axes[1,0].set_xlabel("Résidus")
        axes[1,0].set_title("Distribution des résidus", fontweight="bold")

        # Coefficients (sans constante)
        params = model.params.drop("const", errors="ignore")
        pvals  = model.pvalues.drop("const", errors="ignore")
        colors = ["steelblue" if p < 0.05 else "lightgray"
                  for p in pvals]
        axes[1,1].barh(params.index, params.values, color=colors)
        axes[1,1].axvline(0, color="red", linewidth=1)
        axes[1,1].set_title("Coefficients (bleu = significatif)",
                            fontweight="bold")

        fig.suptitle(f"Diagnostics régression : {label}",
                     fontsize=14, fontweight="bold")
        plt.tight_layout()
        self._save(fig, f"regression_diagnostics_{label}")