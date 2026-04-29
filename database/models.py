"""
ScienceHub ALECSO - Modèles Python des tables PostgreSQL
Dataclasses utilisées par tous les agents.
"""

from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Optional


@dataclass
class Article:
    """Représente une ligne de la table articles."""
    id: int
    title: str
    authors:  Optional[str] = None
    keywords: Optional[str] = None
    abstract:         Optional[str]  = None
    publication_year: Optional[int]  = None
    publication_date: Optional[date] = None
    source: str            = ""
    pillar: Optional[str]  = None   # sciences | education | culture
    venue:  Optional[str]  = None   # peuplé par ACL, ERIC, SemanticScholar
    doi:            Optional[str]  = None
    url:            Optional[str]  = None
    pdf_url:        Optional[str]  = None
    pdf_local_path: Optional[str]  = None
    pdf_downloaded: bool           = False
    is_arabic_focused: bool         = False
    primary_topic:     Optional[str] = None
    secondary_topics:  list          = field(default_factory=list)   # TEXT[] en DB
    region:            Optional[str] = None
    country_affiliations: list       = field(default_factory=list)
    num_authors:       Optional[int]   = None
    citations_count:   int             = 0
    citation_velocity: Optional[float] = None
    publication_type: Optional[str]  = None
    external_id:      Optional[str]  = None
    collected_date:   Optional[datetime] = None
    enriched_at:      Optional[datetime] = None
    metadata:         dict           = field(default_factory=dict)

    # ── Helpers pour les agents qui ont besoin de listes ─────────────

    def get_authors_list(self) -> list:
        """Retourne les auteurs sous forme de liste Python."""
        if not self.authors:
            return []
        return [a.strip() for a in self.authors.split("|") if a.strip()]

    def get_keywords_list(self) -> list:
        """Retourne les keywords sous forme de liste Python."""
        if not self.keywords:
            return []
        return [k.strip() for k in self.keywords.split("|") if k.strip()]


@dataclass
class ExtractedEntity:
    """Représente une entité extraite (table extracted_entities)."""
    article_id:      int
    text:            str
    normalized_text: str
    entity_type:     str    # PERSON | ORG | GPE | PRODUCT | MODEL | DATASET
    source_field:    str    # title | abstract | pdf
    start_char:      int
    end_char:        int
    confidence:      float
    model_used:      str
    language:        str
    id:              Optional[int] = None


@dataclass
class ExtractedRelation:
    """Représente une relation entre entités (table extracted_relations)."""
    article_id:   int
    source_text:  str
    target_text:  str
    relation_type: str    # AFFILIATION | COLLABORATION | USES | CITES | DEVELOPS
    confidence:   float
    source_field: str
    source_entity_id: Optional[int] = None
    target_entity_id: Optional[int] = None
    id:               Optional[int] = None


@dataclass
class ExtractionLog:
    """Log de traitement d'un article (table extraction_logs)."""
    article_id:      int
    status:          str    # success | partial | failed | skipped
    depth_used:      str    # metadata | abstract | full
    pdf_parsed:      bool  = False
    ocr_used:        bool  = False
    entities_found:  int   = 0
    relations_found: int   = 0
    duration_ms:     int   = 0
    error_message:   Optional[str] = None
    agent_version:   str   = "1.0.0"