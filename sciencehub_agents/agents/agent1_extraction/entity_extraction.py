"""
ScienceHub ALECSO - Agent 1 : Orchestrateur principal
Coordonne NER + PDF + relations + écriture PostgreSQL
"""

from __future__ import annotations
import json
from pathlib import Path
import sys
import time
from typing import Optional

_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

import psycopg2.extras
from loguru import logger

from database.db import get_cursor
from utils.config_loader import load_config
from .ner_pipeline import NERPipeline, EntitySpan
from .pdf_parser import PDFParser
from .text_metrics import compute_text_metrics
from .disambiguation import EntityDisambiguator
from .relation_extractor import RelationExtractor, RelationSpan


class EntityExtractor:
    """
    Orchestrateur Agent 1.

    Pour chaque article :
        1. Lecture PostgreSQL
        2. Détermination profondeur (metadata / abstract / full)
        3. NER titre + abstract
        4. Parsing PDF (si disponible)
        5. NER texte PDF
        6. Extraction relations
        7. Désambiguïsation entités
        8. Écriture extracted_entities + extraction_logs
        9. Mise à jour metadata JSON
    """

    VERSION = "1.0.0"

    def __init__(self, config: dict):
        self.config     = config
        ext_cfg         = config["extraction"]
        self.depth      = ext_cfg.get("depth", "full")
        self.batch_size = config["database"].get("batch_commit_size", 500)

        self.ner          = NERPipeline(ext_cfg)
        self.pdf_parser   = PDFParser(ext_cfg)
        self.disambiguator= EntityDisambiguator(ext_cfg)
        self.rel_extractor= RelationExtractor(ext_cfg)

    @classmethod
    def from_config(cls, path: str = "config/agent1.yaml") -> "EntityExtractor":
        return cls(load_config(path))

    # -----------------------------------------------
    # Lecture DB
    # -----------------------------------------------

    def _fetch_articles(
        self,
        article_ids: Optional[list[int]] = None,
        only_unprocessed: bool = True,
    ) -> list[dict]:
        with get_cursor() as cur:
            if article_ids:
                cur.execute(
                    """
                    SELECT id, title, abstract, pdf_local_path,
                           is_arabic_focused, source, primary_topic, publication_year
                    FROM articles WHERE id = ANY(%s) ORDER BY id
                    """,
                    (article_ids,),
                )
            elif only_unprocessed:
                cur.execute(
                    """
                    SELECT a.id, a.title, a.abstract, a.pdf_local_path,
                           a.is_arabic_focused, a.source, a.primary_topic, a.publication_year
                    FROM articles a
                    LEFT JOIN extraction_logs el
                        ON a.id = el.article_id AND el.status = 'success'
                    WHERE el.article_id IS NULL
                    ORDER BY a.id
                    """
                )
            else:
                cur.execute(
                    """
                    SELECT id, title, abstract, pdf_local_path,
                           is_arabic_focused, source, primary_topic, publication_year
                    FROM articles ORDER BY id
                    """
                )
            return [dict(row) for row in cur.fetchall()]

    # -----------------------------------------------
    # Écriture DB
    # -----------------------------------------------

    def _save_entities(self, article_id: int, entities: list[EntitySpan], cur) -> int:
        if not entities:
            return 0
        records = [
            (article_id, e.text, e.normalized_text, e.entity_type,
             e.source_field, e.start_char, e.end_char,
             e.confidence, e.model_used, e.language)
            for e in entities
        ]
        psycopg2.extras.execute_values(
            cur,
            """
            INSERT INTO extracted_entities
                (article_id, text, normalized_text, entity_type, source_field,
                 start_char, end_char, confidence, model_used, language)
            VALUES %s ON CONFLICT DO NOTHING
            """,
            records,
        )
        return len(records)

    def _save_relations(self, article_id: int, relations: list[RelationSpan], cur) -> int:
        if not relations:
            return 0
        records = [
            (article_id, r.source_text, r.target_text,
             r.relation_type, r.confidence, r.source_field)
            for r in relations
        ]
        psycopg2.extras.execute_values(
            cur,
            """
            INSERT INTO extracted_relations
                (article_id, source_text, target_text,
                 relation_type, confidence, source_field)
            VALUES %s ON CONFLICT DO NOTHING
            """,
            records,
        )
        return len(records)

    def _save_log(self, article_id: int, status: str, depth: str,
                  pdf_parsed: bool, ocr_used: bool,
                  n_entities: int, n_relations: int,
                  duration_ms: int, error: Optional[str], cur) -> None:
        cur.execute(
            """
            INSERT INTO extraction_logs
                (article_id, status, depth_used, pdf_parsed, ocr_used,
                 entities_found, relations_found, duration_ms, error_message, agent_version)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
            """,
            (article_id, status, depth, pdf_parsed, ocr_used,
             n_entities, n_relations, duration_ms, error, self.VERSION),
        )

    def _update_metadata(self, article_id: int, metrics: dict, cur) -> None:
        if not metrics:
            return
        cur.execute(
            """
            UPDATE articles
            SET metadata = jsonb_set(COALESCE(metadata,'{}'), '{text_metrics}', %s::jsonb),
                enriched_at = NOW()
            WHERE id = %s
            """,
            (json.dumps(metrics), article_id),
    )

    # -----------------------------------------------
    # Traitement unitaire
    # -----------------------------------------------

    def _determine_depth(self, article: dict) -> str:
        has_abstract = bool((article.get("abstract") or "").strip())
        has_pdf      = bool((article.get("pdf_local_path") or "").strip())
        if self.depth == "full" and has_pdf:
            return "full"
        if has_abstract:
            return "abstract"
        return "metadata"

    def process_article(self, article: dict) -> dict:
        t0         = time.monotonic()
        aid        = article["id"]
        all_entities   = []
        all_relations  = []
        pdf_parsed = False
        ocr_used   = False
        depth      = self._determine_depth(article)
        error      = None

        try:
            # --- Titre ---
            title = (article.get("title") or "").strip()
            if title:
                res = self.ner.extract(aid, title, "title")
                all_entities.extend(res.entities)
                all_relations.extend(self.rel_extractor.extract(title, "title"))

            # --- Abstract ---
            abstract = (article.get("abstract") or "").strip()
            if depth in ("abstract", "full") and abstract:
                res = self.ner.extract(aid, abstract, "abstract")
                all_entities.extend(res.entities)
                all_relations.extend(self.rel_extractor.extract(abstract, "abstract"))
                text_metrics = compute_text_metrics(abstract)
            else:
                text_metrics = {}

            # --- PDF ---
            if depth == "full":
                pdf_res = self.pdf_parser.parse(article.get("pdf_local_path"))
                if pdf_res.success and pdf_res.text:
                    pdf_parsed = True
                    ocr_used   = (pdf_res.strategy.value == "ocr")
                    # Filtrer : utiliser seulement les 3000 premiers chars
                    # pour éviter les annexes/références en langue étrangère
                    pdf_text_clean = pdf_res.text[:3000]
                    res = self.ner.extract(aid, pdf_text_clean, "pdf")
                    all_entities.extend(res.entities)
                    all_relations.extend(self.rel_extractor.extract(pdf_text_clean, "pdf"))

            # --- Désambiguïsation ---
            all_entities = self.disambiguator.normalize_batch(all_entities)

            # --- Écriture DB ---
            ms = int((time.monotonic() - t0) * 1000)
            with get_cursor() as cur:
                n_e = self._save_entities(aid, all_entities, cur)
                n_r = self._save_relations(aid, all_relations, cur)
                self._save_log(aid, "success", depth, pdf_parsed, ocr_used,
                               n_e, n_r, ms, None, cur)
                self._update_metadata(aid, text_metrics, cur)

            return {"article_id": aid, "status": "success",
                    "entities": n_e, "relations": n_r,
                    "depth": depth, "duration_ms": ms}

        except Exception as e:
            ms    = int((time.monotonic() - t0) * 1000)
            error = str(e)
            logger.error(f"Article {aid} : {e}")
            try:
                with get_cursor() as cur:
                    self._save_log(aid, "failed", depth, pdf_parsed, ocr_used,
                                   0, 0, ms, error, cur)
            except Exception:
                pass
            return {"article_id": aid, "status": "failed",
                    "entities": 0, "relations": 0,
                    "depth": depth, "duration_ms": ms, "error": error}

    # -----------------------------------------------
    # Exécution principale
    # -----------------------------------------------

    def run(
        self,
        article_ids: Optional[list[int]] = None,
        only_unprocessed: bool = True,
    ) -> dict:
        logger.info("=" * 55)
        logger.info("Agent 1 — Démarrage extraction NLP")
        logger.info("=" * 55)

        articles = self._fetch_articles(article_ids, only_unprocessed)
        total    = len(articles)

        if total == 0:
            logger.info("Aucun article à traiter")
            return {"total": 0, "success": 0, "failed": 0, "duration_s": 0}

        logger.info(f"Articles à traiter : {total}")
        t0 = time.monotonic()
        success = failed = 0

        for i, article in enumerate(articles):
            result = self.process_article(article)
            if result["status"] == "success":
                success += 1
            else:
                failed += 1

            if (i + 1) % 100 == 0 or (i + 1) == total:
                elapsed = time.monotonic() - t0
                rate = (i + 1) / elapsed if elapsed > 0 else 0
                logger.info(
                    f"[{i+1}/{total}] "
                    f"{rate:.0f} art/s | "
                    f"OK={success} ERR={failed}"
                )

        duration = round(time.monotonic() - t0, 2)
        report   = {
            "total": total, "success": success, "failed": failed,
            "duration_s": duration,
            "articles_per_minute": round(total / (duration / 60), 1),
        }
        logger.info(f"Agent 1 terminé → {report}")
        return report