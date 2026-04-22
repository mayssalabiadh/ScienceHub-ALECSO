"""
ScienceHub ALECSO - Agent 1 : Extraction de relations
Détecte : AFFILIATION, COLLABORATION, USES, CITES, DEVELOPS
"""

from __future__ import annotations
import re
from dataclasses import dataclass
from typing import Optional

from loguru import logger


@dataclass
class RelationSpan:
    source_text: str
    target_text: str
    relation_type: str    # AFFILIATION | COLLABORATION | USES | CITES | DEVELOPS
    confidence: float
    source_field: str


class RelationExtractor:
    """
    Extraction de relations entre entités via patterns linguistiques.

    Relations détectées :
        AFFILIATION  : "X at Y", "X from Y", "X (Y)"
        COLLABORATION: "X and Y collaborated", "joint work by X and Y"
        USES         : "we use X", "based on X", "fine-tuned on X"
        CITES        : "[X]", "as shown by X", "following X"
        DEVELOPS     : "we propose X", "we introduce X", "we present X"
    """

    PATTERNS = {
        "AFFILIATION": [
            r"([\w\s]+?)\s+(?:at|from|of)\s+([\w\s]+(?:University|Institute|Lab|Center|QCRI|KAUST|MIT|Stanford)[\w\s]*)",
            r"([\w]+)\s+\(([\w\s]+(?:University|Institute|Lab|Center)[\w\s]*)\)",
        ],
        "USES": [
            r"(?:we\s+)?(?:use|utilize|employ|apply|leverage)\s+([\w\-]+(?:\s[\w\-]+)?)",
            r"(?:based\s+on|built\s+on|fine-?tuned\s+on)\s+([\w\-]+(?:\s[\w\-]+)?)",
            r"(?:using|with)\s+(?:the\s+)?([\w\-]+(?:\s[\w\-]+)?)\s+(?:model|framework|dataset|approach)",
        ],
        "DEVELOPS": [
            r"(?:we\s+)?(?:propose|introduce|present|develop|design)\s+([\w\-]+(?:\s[\w\-]+)?)",
            r"(?:our\s+)(?:proposed\s+)?([\w\-]+(?:\s[\w\-]+)?)\s+(?:model|system|approach|framework|method)",
        ],
        "COLLABORATION": [
            r"(?:collaboration|joint\s+work|partnership)\s+(?:between|with)\s+([\w\s]+)\s+and\s+([\w\s]+)",
            r"([\w\s]+(?:University|Institute)[\w\s]*)\s+and\s+([\w\s]+(?:University|Institute)[\w\s]*)",
        ],
    }

    def __init__(self, config: dict):
        features = config.get("features", {})
        self.enabled = features.get("extract_relations", True)
        self._compiled = {
            rtype: [re.compile(p, re.IGNORECASE) for p in patterns]
            for rtype, patterns in self.PATTERNS.items()
        }

    def extract(
        self,
        text: str,
        source_field: str,
    ) -> list[RelationSpan]:
        if not self.enabled or not text:
            return []

        relations = []
        for rtype, patterns in self._compiled.items():
            for pattern in patterns:
                for match in pattern.finditer(text):
                    groups = [g.strip() for g in match.groups() if g and len(g.strip()) > 2]
                    if len(groups) >= 2:
                        relations.append(RelationSpan(
                            source_text=groups[0][:200],
                            target_text=groups[1][:200],
                            relation_type=rtype,
                            confidence=0.75,
                            source_field=source_field,
                        ))
                    elif len(groups) == 1 and rtype in ("USES", "DEVELOPS"):
                        # Relations unaires (source = article implicite)
                        relations.append(RelationSpan(
                            source_text="[ARTICLE]",
                            target_text=groups[0][:200],
                            relation_type=rtype,
                            confidence=0.70,
                            source_field=source_field,
                        ))

        return self._deduplicate(relations)

    def _deduplicate(self, relations: list[RelationSpan]) -> list[RelationSpan]:
        seen = set()
        result = []
        for r in relations:
            key = (r.source_text.lower(), r.target_text.lower(), r.relation_type)
            if key not in seen:
                seen.add(key)
                result.append(r)
        return result