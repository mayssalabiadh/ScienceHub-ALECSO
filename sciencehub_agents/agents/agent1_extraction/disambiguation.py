"""
ScienceHub ALECSO - Agent 1 : Désambiguïsation entités
Deux niveaux :
    1. Dictionnaire d'alias (rapide)
    2. Sentence-BERT similarité cosine (précis, fallback)
"""

from __future__ import annotations
from loguru import logger

try:
    from sentence_transformers import SentenceTransformer
    import numpy as np
    SBERT_AVAILABLE = True
except ImportError:
    SBERT_AVAILABLE = False
    logger.warning("sentence-transformers absent → désambiguïsation par dictionnaire uniquement")


class EntityDisambiguator:
    """
    Normalise et fusionne les variantes d'entités.

    Niveau 1 — Dictionnaire d'alias (config YAML) :
        "QCRI" → "Qatar Computing Research Institute"  (instantané)

    Niveau 2 — Sentence-BERT cosine similarity (fallback) :
        "Qatar CRI" → embedding → similarité 0.94 → "Qatar Computing Research Institute"
        Utilisé uniquement si l'entité n'est pas dans le dictionnaire.
    """

    # Base étendue d'institutions arabes et internationales
    CANONICAL_INSTITUTIONS = [
        "Qatar Computing Research Institute",
        "King Abdullah University of Science and Technology",
        "King Abdulaziz City for Science and Technology",
        "King Fahd University of Petroleum and Minerals",
        "American University of Beirut",
        "American University in Cairo",
        "NYU Abu Dhabi",
        "Mohamed bin Zayed University of Artificial Intelligence",
        "University of Jordan",
        "Cairo University",
        "University of Tunis",
        "Mohammed V University",
        "Massachusetts Institute of Technology",
        "Stanford University",
        "Carnegie Mellon University",
        "Google DeepMind",
        "Meta AI Research",
        "Microsoft Research",
        "OpenAI",
        "Hugging Face",
    ]

    def __init__(self, config: dict):
        dis_cfg = config.get("entity_disambiguation", {})
        self.enabled   = dis_cfg.get("enabled", True)
        self.threshold = dis_cfg.get("similarity_threshold", 0.85)

        # Niveau 1 : dictionnaire alias
        raw_aliases: dict = dis_cfg.get("known_aliases", {})
        self._aliases = {k.lower(): v for k, v in raw_aliases.items()}

        # Niveau 2 : Sentence-BERT
        self._sbert   = None
        self._canon_embeddings = None
        if self.enabled:
            self._load_sbert()

        logger.info(
            f"Disambiguator : {len(self._aliases)} alias | "
            f"SBERT={'activé' if self._sbert else 'désactivé'}"
        )

    def _load_sbert(self) -> None:
        """Charge Sentence-BERT et précalcule les embeddings canoniques."""
        if not SBERT_AVAILABLE:
            return
        try:
            # Modèle léger et rapide (80 MB)
            self._sbert = SentenceTransformer("all-MiniLM-L6-v2")
            # Précalcul embeddings institutions canoniques (fait une seule fois)
            self._canon_embeddings = self._sbert.encode(
                self.CANONICAL_INSTITUTIONS,
                normalize_embeddings=True,
                show_progress_bar=False,
            )
            logger.info(
                f"Sentence-BERT chargé : all-MiniLM-L6-v2 | "
                f"{len(self.CANONICAL_INSTITUTIONS)} institutions indexées"
            )
        except Exception as e:
            logger.warning(f"Sentence-BERT échec : {e}")
            self._sbert = None

    def _sbert_normalize(self, text: str, entity_type: str) -> str:
        """
        Cherche l'institution canonique la plus similaire via cosine similarity.
        Utilisé uniquement pour les entités ORG non trouvées dans le dictionnaire.
        """
        if not self._sbert or entity_type != "ORG":
            return text

        try:
            # Encoder l'entité à normaliser
            query_embedding = self._sbert.encode(
                text,
                normalize_embeddings=True,
                show_progress_bar=False,
            )
            # Calculer similarités cosine avec toutes les institutions
            similarities = np.dot(self._canon_embeddings, query_embedding)
            best_idx     = int(np.argmax(similarities))
            best_score   = float(similarities[best_idx])

            if best_score >= self.threshold:
                canonical = self.CANONICAL_INSTITUTIONS[best_idx]
                logger.debug(
                    f"SBERT : '{text}' → '{canonical}' "
                    f"(score={best_score:.3f})"
                )
                return canonical
        except Exception as e:
            logger.warning(f"SBERT normalize error : {e}")

        return text

    def normalize(self, text: str, entity_type: str) -> str:
        """
        Normalise une entité en deux étapes :
            1. Cherche dans le dictionnaire d'alias (rapide)
            2. Si non trouvé → Sentence-BERT (précis)
        """
        if not self.enabled:
            return text.strip()

        cleaned = text.strip()
        lookup  = cleaned.lower()

        # Niveau 1 : dictionnaire
        if lookup in self._aliases:
            return self._aliases[lookup]

        # Règle acronymes (ex: "QCRI" → chercher initiales)
        if cleaned.isupper() and len(cleaned) >= 2:
            for alias_key, canonical in self._aliases.items():
                initials = "".join(
                    w[0] for w in canonical.split() if w[0].isupper()
                )
                if initials.lower() == lookup:
                    return canonical

        # Niveau 2 : Sentence-BERT (uniquement pour ORG)
        return self._sbert_normalize(cleaned, entity_type)

    def normalize_batch(self, entities: list) -> list:
        """Normalise toute une liste d'EntitySpan en place."""
        for entity in entities:
            entity.normalized_text = self.normalize(
                entity.text, entity.entity_type
            )
        return entities