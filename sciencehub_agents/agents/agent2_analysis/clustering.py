"""
ScienceHub ALECSO — Agent 2 : Clustering thématique
Sentence-BERT embeddings + K-Means/DBSCAN + TF-IDF caractérisation.
"""

from __future__ import annotations
import pickle
from pathlib import Path

import pandas as pd
import numpy as np
from sklearn.cluster import KMeans, DBSCAN
from sklearn.metrics import silhouette_score
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.decomposition import PCA
from loguru import logger
from .visualizer import Visualizer


class ThematicClustering:
    """
    Segmentation thématique non supervisée des abstracts.

    Pipeline :
        1. Embeddings via Sentence-BERT all-MiniLM-L6-v2
        2. Sélection K optimal (coude + silhouette)
        3. K-Means clustering
        4. Fallback DBSCAN si silhouette < seuil
        5. Caractérisation clusters via TF-IDF
    """

    def __init__(self, config: dict, visualizer: Visualizer):
        self.config     = config
        self.visualizer = visualizer
        self.results    = {}
        self.cfg        = config.get("clustering", {})
        self.models_dir = Path(config["outputs"]["models_dir"])
        self.clusters_dir = Path(config["outputs"]["clusters_dir"])
        self._sbert     = None

    def _load_sbert(self):
        """Charge Sentence-BERT (lazy loading)."""
        if self._sbert is None:
            from sentence_transformers import SentenceTransformer
            model_name = self.cfg.get("sbert_model", "all-MiniLM-L6-v2")
            self._sbert = SentenceTransformer(model_name)
            logger.info(f"Sentence-BERT chargé : {model_name}")
        return self._sbert

    def compute(self, df: pd.DataFrame) -> pd.DataFrame:
        logger.info("Clustering thématique — démarrage")

        # Préparer les textes
        texts = self._prepare_texts(df)

        # Embeddings
        embeddings = self._compute_embeddings(texts)

        # Sélection K optimal
        k_optimal, scores = self._select_k(embeddings)

        # Clustering
        labels, model = self._cluster(embeddings, k_optimal)

        # Évaluation
        sil_score = silhouette_score(embeddings, labels)
        logger.info(f"Silhouette score final : {sil_score:.3f}")

        if sil_score < self.cfg.get("silhouette_threshold", 0.3):
            logger.warning(
                f"Silhouette {sil_score:.3f} < seuil → DBSCAN suggéré"
            )
            labels, model = self._cluster_dbscan(embeddings)

        # Ajouter labels au DataFrame
        df = df.copy()
        df["cluster"] = labels

        # Caractérisation clusters
        cluster_info = self._characterize_clusters(df, texts, labels)

        # Sauvegardes
        self._save_model(model, "kmeans_model.pkl")
        self._save_embeddings(embeddings, labels)

        self.results = {
            "k_optimal"    : int(k_optimal),
            "silhouette"   : round(float(sil_score), 4),
            "k_scores"     : scores,
            "cluster_info" : cluster_info,
            "n_articles"   : int(len(df)),
        }

        self.visualizer.plot_clusters(embeddings, labels, cluster_info)

        logger.info(f"Clustering terminé : {k_optimal} clusters")
        return df[["id", "cluster", "primary_topic", "is_arabic",
                   "publication_year", "citation_count"]]

    # -----------------------------------------------
    # Préparation textes
    # -----------------------------------------------

    def _prepare_texts(self, df: pd.DataFrame) -> list[str]:
        """Combine title + abstract pour chaque article."""
        texts = []
        for _, row in df.iterrows():
            title    = str(row.get("title", "") or "")
            abstract = str(row.get("abstract", "") or "")
            combined = f"{title}. {abstract}".strip()
            texts.append(combined[:512])  # limite tokens BERT
        return texts

    # -----------------------------------------------
    # Embeddings
    # -----------------------------------------------

    def _compute_embeddings(self, texts: list[str]) -> np.ndarray:
        """Calcule les embeddings Sentence-BERT."""
        # Vérifier si embeddings déjà calculés (cache)
        cache_path = self.models_dir / "embeddings_cache.pkl"
        if cache_path.exists():
            logger.info("Embeddings chargés depuis cache")
            with open(cache_path, "rb") as f:
                return pickle.load(f)

        logger.info(f"Calcul embeddings pour {len(texts)} textes...")
        sbert = self._load_sbert()
        embeddings = sbert.encode(
            texts,
            batch_size=64,
            show_progress_bar=True,
            normalize_embeddings=True,
        )

        # Sauvegarder cache
        with open(cache_path, "wb") as f:
            pickle.dump(embeddings, f)
        logger.info(f"Embeddings sauvegardés : {embeddings.shape}")

        return embeddings

    # -----------------------------------------------
    # Sélection K optimal
    # -----------------------------------------------

    def _select_k(self, embeddings: np.ndarray) -> tuple[int, list]:
        """
        Sélectionne K optimal via méthode du coude + silhouette.
        Évalue K ∈ [k_min, k_max].
        """
        k_min   = self.cfg.get("k_min", 2)
        k_max   = self.cfg.get("k_max", 15)
        rs      = self.cfg.get("random_state", 42)

        wcss_scores = []
        sil_scores  = []
        k_range     = range(k_min, k_max + 1)

        logger.info(f"Évaluation K ∈ [{k_min}, {k_max}]...")

        for k in k_range:
            km = KMeans(n_clusters=k, random_state=rs, n_init=10)
            labels = km.fit_predict(embeddings)
            wcss_scores.append(float(km.inertia_))
            sil = silhouette_score(embeddings, labels)
            sil_scores.append(float(sil))
            logger.debug(f"K={k} : WCSS={km.inertia_:.0f}, Silhouette={sil:.3f}")

        # K optimal = meilleur silhouette
        best_idx = int(np.argmax(sil_scores))
        k_optimal = list(k_range)[best_idx]

        scores = [
            {"k": k, "wcss": wcss_scores[i], "silhouette": sil_scores[i]}
            for i, k in enumerate(k_range)
        ]

        self.visualizer.plot_elbow_silhouette(scores)
        logger.info(f"K optimal : {k_optimal} (silhouette={sil_scores[best_idx]:.3f})")

        return k_optimal, scores

    # -----------------------------------------------
    # Clustering K-Means
    # -----------------------------------------------

    def _cluster(self, embeddings: np.ndarray,
                 k: int) -> tuple[np.ndarray, KMeans]:
        """Applique K-Means avec K optimal."""
        rs = self.cfg.get("random_state", 42)
        km = KMeans(n_clusters=k, random_state=rs, n_init=10)
        labels = km.fit_predict(embeddings)
        return labels, km

    # -----------------------------------------------
    # Fallback DBSCAN
    # -----------------------------------------------

    def _cluster_dbscan(self, embeddings: np.ndarray) -> tuple[np.ndarray, DBSCAN]:
        """Fallback DBSCAN si silhouette K-Means insuffisante."""
        logger.info("Clustering DBSCAN (fallback)...")
        db = DBSCAN(
            eps=self.cfg.get("dbscan_eps", 0.5),
            min_samples=self.cfg.get("dbscan_min_samples", 5),
            metric="cosine",
        )
        labels = db.fit_predict(embeddings)
        n_clusters = len(set(labels)) - (1 if -1 in labels else 0)
        n_noise    = int((labels == -1).sum())
        logger.info(f"DBSCAN : {n_clusters} clusters, {n_noise} points bruit")
        return labels, db

    # -----------------------------------------------
    # Caractérisation clusters
    # -----------------------------------------------

    def _characterize_clusters(self, df: pd.DataFrame,
                                texts: list[str],
                                labels: np.ndarray) -> list[dict]:
        """
        Caractérise chaque cluster via :
        - Mots-clés TF-IDF dominants
        - Topic principal
        - Part arabophone
        - Citations moyennes
        """
        n_keywords = self.cfg.get("tfidf_top_keywords", 10)
        tfidf = TfidfVectorizer(
            max_features=5000,
            stop_words="english",
            ngram_range=(1, 2),
        )
        tfidf_matrix = tfidf.fit_transform(texts)
        feature_names = tfidf.get_feature_names_out()

        cluster_info = []
        unique_labels = sorted(set(labels))

        for cluster_id in unique_labels:
            if cluster_id == -1:
                continue  # bruit DBSCAN

            mask = labels == cluster_id
            cluster_texts = tfidf_matrix[mask]

            # Mots-clés TF-IDF
            mean_tfidf = cluster_texts.mean(axis=0).A1
            top_idx = mean_tfidf.argsort()[-n_keywords:][::-1]
            keywords = [feature_names[i] for i in top_idx]

            # Stats cluster
            df_cluster = df[mask]
            info = {
                "cluster_id"    : int(cluster_id),
                "size"          : int(mask.sum()),
                "pct_total"     : round(mask.sum() / len(labels) * 100, 1),
                "keywords"      : keywords,
                "top_topic"     : df_cluster["primary_topic"].mode().iloc[0]
                                  if not df_cluster.empty else "N/A",
                "pct_arabic"    : round(df_cluster["is_arabic"].mean() * 100, 1),
                "citation_mean" : round(df_cluster["citation_count"].mean(), 2),
                "year_mean"     : round(df_cluster["publication_year"].mean(), 1),
            }
            cluster_info.append(info)
            logger.info(
                f"Cluster {cluster_id} : {info['size']} articles, "
                f"topic={info['top_topic']}, mots-clés={keywords[:3]}"
            )

        # Sauvegarder résumé clusters
        import json
        out = self.clusters_dir / "cluster_summary.json"
        with open(out, "w", encoding="utf-8") as f:
            json.dump(cluster_info, f, ensure_ascii=False, indent=2)

        return cluster_info

    # -----------------------------------------------
    # Sauvegardes
    # -----------------------------------------------

    def _save_model(self, model, filename: str) -> None:
        path = self.models_dir / filename
        with open(path, "wb") as f:
            pickle.dump(model, f)
        logger.info(f"Modèle sauvegardé : {path}")

    def _save_embeddings(self, embeddings: np.ndarray,
                         labels: np.ndarray) -> None:
        path = self.models_dir / "embeddings_with_labels.pkl"
        with open(path, "wb") as f:
            pickle.dump({"embeddings": embeddings, "labels": labels}, f)