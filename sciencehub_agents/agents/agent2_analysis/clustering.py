"""
ScienceHub ALECSO — Agent 2 : Clustering thématique
Sentence-BERT embeddings + K-Means/DBSCAN + TF-IDF caractérisation.
"""

from __future__ import annotations
import pickle
import json
from pathlib import Path

import pandas as pd
import numpy as np
from sklearn.cluster import KMeans, DBSCAN
from sklearn.metrics import silhouette_score
from sklearn.feature_extraction.text import TfidfVectorizer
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
        self.config = config
        self.visualizer = visualizer
        self.results = {}
        self.cfg = config.get("clustering", {})
        self.models_dir = Path(config["outputs"]["models_dir"])
        self.clusters_dir = Path(config["outputs"]["clusters_dir"])
        self._sbert = None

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

        #Verification du nombre d'articles
        if len(df) < 500:
            logger.warning(
                f"Clustering ignoré : {len(df)} articles < 500 minimum. "
                f"Utiliser --all pour clusterer le corpus complet."
            )
            self.results = {"warning": "insufficient_data", "count": len(df)}
            return df[["id", "primary_topic", "is_arabic", "publication_year", "citation_count"]]
    
        # Préparer les textes
        texts = self._prepare_texts(df)
        
        # Garder l'index original pour l'alignement
        original_index = df.index.copy()

        # Embeddings
        embeddings = self._compute_embeddings(texts)

        # Sélection K optimal
        k_optimal, scores = self._select_k(embeddings)

        # Clustering K-Means initial
        labels, model = self._cluster(embeddings, k_optimal)

        # Évaluation silhouette
        sil_score = silhouette_score(embeddings, labels)
        logger.info(f"Silhouette score K-Means : {sil_score:.3f}")

        # Fallback DBSCAN si silhouette insuffisante
        if sil_score < self.cfg.get("silhouette_threshold", 0.3):
            logger.warning(
                f"Silhouette {sil_score:.3f} < seuil → Fallback DBSCAN"
            )
            labels, model = self._cluster_dbscan(embeddings)
            # Recalculer silhouette pour DBSCAN (optionnel, pour info)
            if len(set(labels)) > 1:  # Au moins 2 clusters non-noise
                sil_score = silhouette_score(
                    embeddings[labels != -1], 
                    labels[labels != -1]
                )
                logger.info(f"Silhouette score DBSCAN (hors noise) : {sil_score:.3f}")

        # ✅ FIX CRITIQUE : Assigner les labels avec alignement explicite
        df = df.copy().reset_index(drop=True)  # Réinitialiser l'index pour éviter les conflits
        
        # Vérifier la longueur avant assignation
        if len(labels) != len(df):
            logger.error(
                f"Mismatch longueur : labels={len(labels)}, df={len(df)}. "
                f"Utilisation du fallback sur les premiers {min(len(labels), len(df))} éléments."
            )
            # Tronquer ou pad pour éviter le crash
            if len(labels) > len(df):
                labels = labels[:len(df)]
            else:
                # Pad avec -1 (noise) si labels trop court
                labels = np.pad(labels, (0, len(df) - len(labels)), constant_values=-1)
        
        df["cluster"] = labels.astype(int)

        # Caractérisation clusters (gère automatiquement le noise -1)
        cluster_info = self._characterize_clusters(df, texts, labels)

        # Sauvegardes
        self._save_model(model, "clustering_model.pkl")
        self._save_embeddings(embeddings, labels)

        # Statistiques finales
        n_clusters = len(set(labels)) - (1 if -1 in labels else 0)
        n_noise = int((labels == -1).sum())
        
        self.results = {
            "k_optimal": int(k_optimal),
            "silhouette": round(float(sil_score), 4) if sil_score else None,
            "k_scores": scores,
            "cluster_info": cluster_info,
            "n_articles": int(len(df)),
            "n_clusters": n_clusters,
            "n_noise": n_noise,
            "method": "dbscan" if n_noise > 0 else "kmeans",
        }

        # Visualisation
        self.visualizer.plot_clusters(embeddings, labels, cluster_info)

        logger.info(
            f"Clustering terminé : {n_clusters} clusters, "
            f"{n_noise} noise points ({n_noise/len(df)*100:.1f}%)"
        )
        
        # Retourner uniquement les colonnes utiles pour la suite
        return df[["id", "cluster", "primary_topic", "is_arabic",
                   "publication_year", "citation_count"]]

    # -----------------------------------------------
    # Préparation textes
    # -----------------------------------------------

    def _prepare_texts(self, df: pd.DataFrame) -> list[str]:
        """Combine title + abstract pour chaque article."""
        texts = []
        for _, row in df.iterrows():
            title = str(row.get("title", "") or "")
            abstract = str(row.get("abstract", "") or "")
            combined = f"{title}. {abstract}".strip()
            texts.append(combined[:512])  # Limite tokens BERT
        return texts

    # -----------------------------------------------
    # Embeddings
    # -----------------------------------------------

    def _compute_embeddings(self, texts: list[str]) -> np.ndarray:
        cache_path = self.models_dir / "embeddings_cache.pkl"

        if cache_path.exists():
            try:
                with open(cache_path, "rb") as f:
                    cached = pickle.load(f)
                    embeddings = cached['embeddings'] if isinstance(cached, dict) else cached

                # FIX: invalider le cache si taille incompatible avec les textes actuels
                if len(embeddings) == len(texts):
                    logger.info("Embeddings chargés depuis cache")
                    return embeddings
                else:
                    logger.warning(
                        f"Cache incompatible : {len(embeddings)} embeddings "
                        f"pour {len(texts)} textes → recalcul"
                    )
            except Exception as e:
                logger.warning(f"Cache corrompu, recalcul : {e}")

        logger.info(f"Calcul embeddings pour {len(texts)} textes...")
        sbert = self._load_sbert()
        embeddings = sbert.encode(
            texts,
            batch_size=64,
            show_progress_bar=True,
            normalize_embeddings=True,
        )

        self.models_dir.mkdir(parents=True, exist_ok=True)
        with open(cache_path, "wb") as f:
            pickle.dump(embeddings, f)
        logger.info(f"Embeddings sauvegardés : {embeddings.shape}")
        return embeddings

    # -----------------------------------------------
    # Sélection K optimal
    # -----------------------------------------------

    def _select_k(self, embeddings: np.ndarray) -> tuple[int, list]:
        """Sélectionne K optimal via méthode du coude + silhouette."""
        k_min = self.cfg.get("k_min", 2)
        k_max = self.cfg.get("k_max", 15)
        rs = self.cfg.get("random_state", 42)

        wcss_scores = []
        sil_scores = []
        k_range = range(k_min, k_max + 1)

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

    def _cluster(self, embeddings: np.ndarray, k: int) -> tuple[np.ndarray, KMeans]:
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
            n_jobs=-1  # Parallélisation
        )
        labels = db.fit_predict(embeddings)
        
        n_clusters = len(set(labels)) - (1 if -1 in labels else 0)
        n_noise = int((labels == -1).sum())
        
        logger.info(f"DBSCAN : {n_clusters} clusters, {n_noise} points noise ({n_noise/len(labels)*100:.1f}%)")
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
        
        # TF-IDF sur tous les textes (y compris noise, pour cohérence)
        tfidf = TfidfVectorizer(
            max_features=5000,
            stop_words="english",
            ngram_range=(1, 2),
            min_df=2,  # Ignorer les mots trop rares
            max_df=0.8  # Ignorer les mots trop fréquents
        )
        tfidf_matrix = tfidf.fit_transform(texts)
        feature_names = tfidf.get_feature_names_out()

        cluster_info = []
        unique_labels = sorted(set(labels))

        for cluster_id in unique_labels:
            if cluster_id == -1:
                continue  # Skip noise DBSCAN

            mask = labels == cluster_id
            cluster_size = int(mask.sum())
            
            if cluster_size < 2:  # Trop petit pour être significatif
                continue

            # Mots-clés TF-IDF dominants
            cluster_tfidf = tfidf_matrix[mask]
            mean_tfidf = np.asarray(cluster_tfidf.mean(axis=0)).flatten()
            top_idx = mean_tfidf.argsort()[-n_keywords:][::-1]
            keywords = [feature_names[i] for i in top_idx if feature_names[i].strip()]

            # Stats du cluster
            df_cluster = df[mask]
            
            info = {
                "cluster_id": int(cluster_id),
                "size": cluster_size,
                "pct_total": round(cluster_size / len(labels) * 100, 1),
                "keywords": keywords[:n_keywords],  # Sécurité
                "top_topic": df_cluster["primary_topic"].mode().iloc[0] 
                            if not df_cluster.empty and len(df_cluster["primary_topic"].dropna()) > 0 
                            else "N/A",
                "pct_arabic": round(float(df_cluster["is_arabic"].mean()) * 100, 1) 
                             if not df_cluster.empty else 0.0,
                "citation_mean": round(float(df_cluster["citation_count"].mean()), 2) 
                                if not df_cluster.empty and df_cluster["citation_count"].notna().any() 
                                else 0.0,
                "year_mean": round(float(df_cluster["publication_year"].mean()), 1) 
                            if not df_cluster.empty and df_cluster["publication_year"].notna().any() 
                            else 0.0,
            }
            cluster_info.append(info)
            
            logger.info(
                f"Cluster {cluster_id} : {info['size']} articles ({info['pct_total']}%), "
                f"topic={info['top_topic']}, arabic={info['pct_arabic']}%, "
                f"mots-clés={keywords[:3]}"
            )

        # Sauvegarder résumé clusters
        self.clusters_dir.mkdir(parents=True, exist_ok=True)
        out_path = self.clusters_dir / "cluster_summary.json"
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(cluster_info, f, ensure_ascii=False, indent=2)
        logger.info(f"Résumé clusters sauvegardé : {out_path}")

        return cluster_info

    # -----------------------------------------------
    # Sauvegardes
    # -----------------------------------------------

    def _save_model(self, model, filename: str) -> None:
        self.models_dir.mkdir(parents=True, exist_ok=True)
        path = self.models_dir / filename
        with open(path, "wb") as f:
            pickle.dump(model, f)
        logger.info(f"Modèle sauvegardé : {path}")

    def _save_embeddings(self, embeddings: np.ndarray, labels: np.ndarray) -> None:
        self.models_dir.mkdir(parents=True, exist_ok=True)
        path = self.models_dir / "embeddings_with_labels.pkl"
        with open(path, "wb") as f:
            pickle.dump({
                "embeddings": embeddings, 
                "labels": labels,
                "shape": embeddings.shape
            }, f)
        logger.info(f"Embeddings + labels sauvegardés : {path} ({embeddings.shape})")