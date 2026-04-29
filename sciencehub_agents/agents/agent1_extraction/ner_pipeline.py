"""
ScienceHub ALECSO - Agent 1 : Pipeline NER
Extraction entités : spaCy (EN/FR) + SciBERT (entités scientifiques) + arabic regex
"""

from __future__ import annotations
import re
from dataclasses import dataclass, field
from typing import Optional

from langdetect import detect, LangDetectException
from loguru import logger

try:
    import spacy
    SPACY_AVAILABLE = True
except ImportError:
    SPACY_AVAILABLE = False
    logger.warning("spaCy non installé")

try:
    from transformers import pipeline
    TRANSFORMERS_AVAILABLE = True
except ImportError:
    TRANSFORMERS_AVAILABLE = False
    logger.warning("transformers non installé")


# -----------------------------------------------
# Dataclasses
# -----------------------------------------------

@dataclass
class EntitySpan:
    text: str
    normalized_text: str
    entity_type: str
    source_field: str
    start_char: int
    end_char: int
    confidence: float
    model_used: str
    language: str


@dataclass
class NERResult:
    article_id: int
    entities: list[EntitySpan] = field(default_factory=list)
    language_detected: str = "en"
    model_used: str = ""
    error: Optional[str] = None

    @property
    def entity_count(self) -> int:
        return len(self.entities)

    def by_type(self, entity_type: str) -> list[EntitySpan]:
        return [e for e in self.entities if e.entity_type == entity_type]


# -----------------------------------------------
# Pipeline principal
# -----------------------------------------------

class NERPipeline:
    """
    Pipeline NER multi-langues et multi-modèles.

    Stratégie combinée :
        1. spaCy en_core_web_md  → PERSON, ORG, GPE (textes généraux)
        2. SciBERT               → MODEL, DATASET, entités scientifiques
        3. Regex scientifiques   → modèles IA connus (BERT, GPT, etc.)
        4. Regex arabes          → entités arabes (organisations, pays)

    Pourquoi cette combinaison ?
        - spaCy est rapide et précis pour les entités classiques
        - SciBERT comprend le vocabulaire scientifique que spaCy rate
        - Regex couvre les noms de modèles IA très spécifiques
    """

    # Mapping labels spaCy → types ScienceHub
    SPACY_TYPE_MAP = {
        "PERSON": "PERSON",
        "PER":    "PERSON",
        "ORG":    "ORG",
        "GPE":    "GPE",
        "LOC":    "GPE",
        "PRODUCT":"PRODUCT",
        "FAC":    "ORG",
        "WORK_OF_ART": "DATASET",
    }

    # Mapping labels SciBERT → types ScienceHub
    # SciBERT utilise les labels IOB2 standards
    SCIBERT_TYPE_MAP = {
        "ORG":  "ORG",
        "PER":  "PERSON",
        "LOC":  "GPE",
        "MISC": "PRODUCT",
    }

    # Patterns regex pour modèles IA et datasets connus
    REGEX_PATTERNS = {
        "MODEL": [
            r"\b(GPT-?[234](?:\.\d)?|BERT(?:-[A-Za-z]+)*|RoBERTa|DeBERTa|"
            r"T5(?:-[A-Za-z]+)?|LLaMA-?\d*|Gemini(?:\s\d\.\d)?|"
            r"Claude(?:-[A-Za-z0-9]+)*|Mistral(?:-\d+B)?|Falcon-?\d*B?|"
            r"BLOOM|XLNet|ALBERT|AraBERT|CAMeLBERT|mBERT|XLM-R(?:oBERTa)?|"
            r"Whisper(?:-[A-Za-z]+)?|DALL-?E\s?[23]?|Stable\s?Diffusion)\b"
        ],
        "DATASET": [
            r"\b(SQuAD(?:\s?[12]\.0)?|GLUE|SuperGLUE|ImageNet|COCO|"
            r"WikiText-?\d*|CommonCrawl|CC-100|OSCAR|ANERcorp|ATB|"
            r"Penn\s?Treebank|MNIST|CIFAR-?\d+|MS\s?MARCO|"
            r"Arabic[-\s](?:NLP|QA|NER)\w*)\b"
        ],
        "ORG": [
            r"\b(QCRI|KACST|KFUPM|KAUST|AUB|AUC|"
            r"Qatar\s+Computing\s+Research\s+Institute|"
            r"NYU\s*Abu\s*Dhabi|Mohamed\s+bin\s+Zayed\s+University)\b"
        ],
    }

    # Patterns regex pour entités arabes
    ARABIC_PATTERNS = {
        "ORG": [
            r"جامعة\s+[\u0600-\u06FF\s]{3,30}",
            r"معهد\s+[\u0600-\u06FF\s]{3,30}",
            r"مركز\s+[\u0600-\u06FF\s]{3,30}",
            r"كلية\s+[\u0600-\u06FF\s]{3,30}",
            r"مختبر\s+[\u0600-\u06FF\s]{3,30}",
        ],
        "GPE": [
            r"\b(المملكة\s+العربية\s+السعودية|الإمارات\s+العربية\s+المتحدة|"
            r"قطر|تونس|المغرب|الجزائر|مصر|الأردن|لبنان)\b"
        ],
    }

    def __init__(self, config: dict):
        self.config     = config
        self.thresholds = config.get("ner_threshold", {})
        self._models: dict = {}
        self._scibert_pipeline = None
        self._compiled        = self._compile_patterns(self.REGEX_PATTERNS)
        self._compiled_arabic = self._compile_patterns(self.ARABIC_PATTERNS)
        self._load_models()

    # -----------------------------------------------
    # Initialisation modèles
    # -----------------------------------------------

    def _compile_patterns(self, patterns_dict: dict) -> dict[str, list[re.Pattern]]:
        return {
            etype: [re.compile(p, re.IGNORECASE | re.UNICODE) for p in patterns]
            for etype, patterns in patterns_dict.items()
        }

    def _load_models(self) -> None:
        """Charge spaCy et SciBERT."""
        self._load_spacy()
        self._load_scibert()

    def _load_spacy(self) -> None:
        if not SPACY_AVAILABLE:
            return
        model_cfg: dict = self.config.get("models", {})
        for key, model_name in model_cfg.items():
            if key == "ar" or model_name in ("camel", "ar_core_news_md", "ar_core_news_sm"):
                logger.info("Arabe → mode regex activé")
                continue
            try:
                self._models[key] = spacy.load(model_name)
                logger.info(f"spaCy chargé : {model_name}")
            except OSError:
                logger.warning(f"Modèle spaCy absent : {model_name}")

    def _load_scibert(self) -> None:
        """
        Charge un modèle BERT fine-tuné pour NER.
        Utilise dslim/bert-base-NER (fine-tuné CoNLL-2003, très fiable).
        """
        if not TRANSFORMERS_AVAILABLE:
            logger.warning("transformers absent → SciBERT désactivé")
            return

        scibert_cfg = self.config.get("scibert", {})
        if not scibert_cfg.get("enabled", True):
            logger.info("SciBERT désactivé dans config")
            return

        models_to_try = [
            "dslim/bert-base-NER",        # BERT fine-tuné NER CoNLL-2003 ✅
            "Jean-Baptiste/roberta-large-ner-english",  # RoBERTa NER fallback
        ]

        for model_name in models_to_try:
            try:
                self._scibert_pipeline = pipeline(
                    "ner",
                    model=model_name,
                    aggregation_strategy="simple",
                    device=-1,   
                )
                logger.info(f"SciBERT chargé : {model_name}")
                return
            except Exception as e:
                logger.warning(f"SciBERT {model_name} échec : {e}")

        logger.warning("Aucun modèle SciBERT chargé → NER scientifique désactivé")

    # -----------------------------------------------
    # Helpers
    # -----------------------------------------------

    def detect_language(self, text: str) -> str:
        try:
            lang = detect(text[:500])
            return lang if lang in ("en", "ar", "fr") else "en"
        except LangDetectException:
            return "en"

    def _select_spacy(self, language: str):
        if language == "fr" and "fr" in self._models:
            return self._models["fr"]
        return self._models.get("en") or self._models.get("en_fallback")

    def _threshold(self, entity_type: str) -> float:
        return self.thresholds.get(entity_type, self.thresholds.get("default", 0.60))

    # -----------------------------------------------
    # Extraction spaCy
    # -----------------------------------------------

    def _spacy_extract(self, text: str, source_field: str, language: str, model) -> list[EntitySpan]:
        entities = []
        doc = model(text[:100_000])
        for ent in doc.ents:
            mapped = self.SPACY_TYPE_MAP.get(ent.label_)
            # Exclure fausses entités DATASET ("X et al")
            if mapped == "DATASET" and re.search(r'\bet\s+al\b', ent.text, re.IGNORECASE):
                continue
            if not mapped:
                continue
            confidence = min(0.95, 0.55 + len(ent.text.split()) * 0.08)
            if confidence < self._threshold(mapped):
                continue
            entities.append(EntitySpan(
                text=ent.text.strip(),
                normalized_text=ent.text.strip(),
                entity_type=mapped,
                source_field=source_field,
                start_char=ent.start_char,
                end_char=ent.end_char,
                confidence=confidence,
                model_used=model.meta.get("name", "spacy"),
                language=language,
            ))
        return entities

    # -----------------------------------------------
    # Extraction SciBERT
    # -----------------------------------------------

    def _scibert_extract(self, text: str, source_field: str, language: str) -> list[EntitySpan]:
        """
        Extraction via SciBERT avec truncation manuelle à 512 tokens.
        """
        if not self._scibert_pipeline:
            return []

        entities = []

        try:
            # Truncation manuelle : limiter le texte AVANT d'appeler le pipeline
            # 512 tokens BERT ≈ 350-400 mots ≈ 1800 caractères
            text_truncated = text[:1800]

            results = self._scibert_pipeline(text_truncated)

            for r in results:
                mapped = self.SCIBERT_TYPE_MAP.get(r.get("entity_group", ""))
                if not mapped:
                    continue
                score = float(r.get("score", 0.0))
                if score < self._threshold(mapped):
                    continue

                word = r.get("word", "").strip()
                # FIX: nettoyage sub-tokens BERT plus agressif
                word = word.replace("##", "").strip()
                word = word.lstrip("▁").strip()  # sous-tokens SentencePiece

                # FIX: rejeter fragments courts, ponctuations, chiffres seuls
                if len(word) < 3:
                    continue
                if not any(c.isalpha() for c in word):  # que des chiffres/ponctuation
                    continue
                # FIX: rejeter mots qui commencent en minuscule (sous-tokens)
                if word[0].islower() and mapped in ("ORG", "PERSON", "GPE"):
                    continue
                # FIX: blacklist de faux positifs fréquents
                BLACKLIST = {
                    "fig", "et al", "al", "ref", "tab", "eq",
                    "stair", "con", "chi", "zoh", "matt", "eli"
                }
                if word.lower() in BLACKLIST:
                    continue
                entities.append(EntitySpan(
                    text=word,
                    normalized_text=word,
                    entity_type=mapped,
                    source_field=source_field,
                    start_char=r.get("start", 0),
                    end_char=r.get("end", 0),
                    confidence=score,
                    model_used="scibert",
                    language=language,
                ))

        except Exception as e:
            logger.warning(f"SciBERT error : {e}")

        return entities

    # -----------------------------------------------
    # Extraction regex scientifique
    # -----------------------------------------------

    def _regex_extract(self, text: str, source_field: str, language: str) -> list[EntitySpan]:
        entities = []
        for etype, patterns in self._compiled.items():
            for pattern in patterns:
                for match in pattern.finditer(text):
                    matched = match.group(0).strip()
                    if len(matched) < 2:
                        continue
                    entities.append(EntitySpan(
                        text=matched,
                        normalized_text=matched,
                        entity_type=etype,
                        source_field=source_field,
                        start_char=match.start(),
                        end_char=match.end(),
                        confidence=0.90,
                        model_used="regex",
                        language=language,
                    ))
        return entities

    # -----------------------------------------------
    # Extraction regex arabe
    # -----------------------------------------------

    def _arabic_extract(self, text: str, source_field: str) -> list[EntitySpan]:
        entities = []
        for etype, patterns in self._compiled_arabic.items():
            for pattern in patterns:
                for match in pattern.finditer(text):
                    matched = match.group(0).strip()
                    if len(matched) < 3:
                        continue
                    entities.append(EntitySpan(
                        text=matched,
                        normalized_text=matched,
                        entity_type=etype,
                        source_field=source_field,
                        start_char=match.start(),
                        end_char=match.end(),
                        confidence=0.75,
                        model_used="arabic_regex",
                        language="ar",
                    ))
        return entities

    # -----------------------------------------------
    # Dédoublonnage
    # -----------------------------------------------

    def _deduplicate(self, entities: list[EntitySpan]) -> list[EntitySpan]:
        seen: dict[tuple, EntitySpan] = {}
        for e in entities:
            # FIX: ignorer les entités trop courtes
            if len(e.normalized_text.strip()) < 3:
                continue
            key = (e.normalized_text.lower(), e.entity_type, e.source_field)
            if key not in seen or e.confidence > seen[key].confidence:
                seen[key] = e
        return list(seen.values())

    # -----------------------------------------------
    # Point d'entrée
    # -----------------------------------------------

    def extract(
        self,
        article_id: int,
        text: str,
        source_field: str = "abstract",
        language: Optional[str] = None,
    ) -> NERResult:
        if not text or len(text.strip()) < 10:
            return NERResult(article_id=article_id, error="Texte trop court")

        lang = language or self.detect_language(text)

        try:
            # 1. Regex scientifiques (toutes langues)
            regex_entities = self._regex_extract(text, source_field, lang)

            if lang in ("en", "fr"):
                # 2. spaCy pour PERSON, ORG, GPE
                model = self._select_spacy(lang)
                spacy_entities = (
                    self._spacy_extract(text, source_field, lang, model)
                    if model else []
                )
                # 3. SciBERT pour entités scientifiques
                scibert_entities = self._scibert_extract(text, source_field, lang)

            elif lang == "ar":
                # Regex arabes
                spacy_entities  = self._arabic_extract(text, source_field)
                scibert_entities = self._scibert_extract(text, source_field, lang)
            else:
                spacy_entities   = []
                scibert_entities = []

            all_entities = self._deduplicate(
                spacy_entities + scibert_entities + regex_entities
            )

            models_used = "spacy+scibert+regex" if lang != "ar" else "arabic_regex+scibert"

            return NERResult(
                article_id=article_id,
                entities=all_entities,
                language_detected=lang,
                model_used=models_used,
            )

        except Exception as e:
            logger.error(f"NER article {article_id} : {e}")
            return NERResult(article_id=article_id, error=str(e))