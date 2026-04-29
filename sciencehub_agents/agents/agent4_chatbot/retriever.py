"""
Retriever — PostgreSQL full-text search enrichi + fallback embeddings
ScienceHub ALECSO — Agent 4
Pipeline de recherche :
  1. Full-text GIN PostgreSQL (rapide, ~40 ms)
  2. Si 0 résultats → fallback embeddings Sentence-Transformers (similarité cosinus)
"""
import os
import glob
import json as _json
import threading
import numpy as np
import psycopg2
import psycopg2.extras
import pandas as pd
from psycopg2 import pool as pg_pool
from typing import List, Dict, Optional
from loguru import logger

# ── Silence des warnings de compatibilité TensorFlow/PyTorch (optionnel) ──
import warnings, logging
os.environ['TF_ENABLE_ONEDNN_OPTS'] = '0'
os.environ['TF_CPP_MIN_LOG_LEVEL'] = '3'
warnings.filterwarnings('ignore', category=DeprecationWarning)
warnings.filterwarnings('ignore', category=FutureWarning)
logging.getLogger('tensorflow').setLevel(logging.ERROR)
logging.getLogger('torch').setLevel(logging.ERROR)
# ──────────────────────────────────────────────────────────────────────────


# ================================================================== #
#  Pool de connexions partagé (thread-safe)                          #
# ================================================================== #
_CONNECTION_POOL: Optional[pg_pool.ThreadedConnectionPool] = None


def _init_pool(cfg_db: Dict) -> None:
    """Initialise le pool depuis la config YAML. Appelé par ChatbotEngine.__init__()."""
    global _CONNECTION_POOL
    if _CONNECTION_POOL is not None and not _CONNECTION_POOL.closed:
        return
    _CONNECTION_POOL = pg_pool.ThreadedConnectionPool(
        minconn=cfg_db.get("pool_min", 2),
        maxconn=cfg_db.get("pool_max", 10),
        host=os.getenv("POSTGRES_HOST",     cfg_db.get("host")),
        port=int(os.getenv("POSTGRES_PORT", cfg_db.get("port"))),
        dbname=os.getenv("POSTGRES_DB",     cfg_db.get("dbname")),
        user=os.getenv("POSTGRES_USER",     cfg_db.get("user")),
        password=os.getenv("POSTGRES_PASSWORD", cfg_db.get("password")),
    )
    logger.info(
        f"[Retriever] Pool initialisé "
        f"({cfg_db.get('pool_min',2)}–{cfg_db.get('pool_max',10)} connexions)"
    )


def _get_pool() -> pg_pool.ThreadedConnectionPool:
    if _CONNECTION_POOL is None or _CONNECTION_POOL.closed:
        raise RuntimeError(
            "[Retriever] Pool non initialisé. "
            "Appelez _init_pool(cfg_db) avant d'utiliser ArticleRetriever."
        )
    return _CONNECTION_POOL


# ================================================================== #
#  Introspection colonnes (cache en mémoire)                         #
# ================================================================== #
_TABLE_COLUMNS_CACHE: Dict[str, List[str]] = {}


def _get_table_columns(conn, table: str) -> List[str]:
    """Colonnes réelles d'une table PostgreSQL, mis en cache."""
    if table in _TABLE_COLUMNS_CACHE:
        return _TABLE_COLUMNS_CACHE[table]
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT column_name FROM information_schema.columns "
                "WHERE table_name = %s ORDER BY ordinal_position",
                (table,),
            )
            cols = [row[0] for row in cur.fetchall()]
        _TABLE_COLUMNS_CACHE[table] = cols
        logger.debug(f"[Retriever] Colonnes '{table}': {cols}")
        return cols
    except Exception as e:
        logger.warning(f"[Retriever] Introspection '{table}' échouée: {e}")
        return []


# ================================================================== #
#  ArticleRetriever                                                    #
# ================================================================== #
class ArticleRetriever:
    """
    Recherche enrichie — zéro hardcode.
    Toutes les valeurs proviennent du dict `config` issu du YAML.
    """

    def __init__(self, config: Dict):
        """
        Args:
            config : section complète 'chatbot' du fichier agent4.yaml
        """
        ret_cfg        = config.get("retrieval", {})
        self.top_k     = ret_cfg.get("top_k", 5)
        self.min_score = ret_cfg.get("min_score", 0.0)

        # ── Config embeddings (fallback) ──────────────────────────────
        emb_cfg              = config.get("embeddings", {})
        self._emb_enabled    = emb_cfg.get("enabled", True)
        self._emb_model_name = emb_cfg.get("model", "all-MiniLM-L6-v2")
        self._emb_top_k      = emb_cfg.get("top_k", 5)
        self._emb_min_score  = emb_cfg.get("min_score", 0.25)
        self._emb_cache_path = emb_cfg.get(
            "cache_path",
            os.path.join(os.path.dirname(__file__), "..", "..", "outputs", "agent4",
                         "embeddings_cache.npz"),
        )

        # Lazy loading : modèle et cache chargés au premier appel seulement
        self._emb_model  = None
        self._emb_matrix = None   # (N, 384) numpy array
        self._emb_ids    = None   # liste des article ids correspondants
        self._emb_lock   = threading.Lock()

        # ── Paths Agent 2 ─────────────────────────────────────────────
        out_cfg = config.get("outputs", {})
        self._agent2_dir = os.getenv(
            "AGENT2_OUTPUTS_DIR",
            os.path.join(
                os.path.dirname(__file__), "..", "..",
                out_cfg.get("agent2_path", "outputs/agent2"),
            ),
        )

        # ── Keywords (viennent du YAML) ───────────────────────────────
        kw_cfg            = config.get("retrieval_keywords", {})
        self._kw_trend    = kw_cfg.get("trend",    [])
        self._kw_compare  = kw_cfg.get("compare",  [])
        self._kw_cluster  = kw_cfg.get("cluster",  [])
        self._kw_stats    = kw_cfg.get("stats",    [])
        self._kw_entity   = kw_cfg.get("entity",   [])
        self._kw_person   = kw_cfg.get("person",   [])
        self._kw_relation = kw_cfg.get("relation", [])

        # ── Fallback stats (du YAML) ──────────────────────────────────
        self._fallback_stats = config.get("corpus_fallback", {})

        # ── Noms fichiers CSV Agent 2 ─────────────────────────────────
        csv_cfg                = config.get("agent2_files", {})
        self._csv_descriptive  = csv_cfg.get("descriptive_stats",    "descriptive_stats.csv")
        self._csv_temporal     = csv_cfg.get("temporal_trends",      "temporal_trends.csv")
        self._csv_comparative  = csv_cfg.get("comparative_analysis", "comparative_analysis.csv")
        self._csv_clusters     = csv_cfg.get("cluster_summaries",    "cluster_summaries.csv")
        self._csv_stats_dir    = csv_cfg.get("stats_dir",            "stats")

    # ------------------------------------------------------------------ #
    #  Connexion poolée                                                   #
    # ------------------------------------------------------------------ #
    def _get_conn(self):
        return _get_pool().getconn()

    def _put_conn(self, conn):
        try:
            _get_pool().putconn(conn)
        except Exception:
            pass

    # ================================================================== #
    #  RECHERCHE PRINCIPALE — full-text + fallback embeddings             #
    # ================================================================== #
    def search(self, query: str, filters: Optional[Dict] = None) -> List[Dict]:
        """
        Recherche principale :
          1. Full-text PostgreSQL GIN (rapide)
          2. Si 0 résultats ET embeddings activés → fallback similarité cosinus
        """
        results = self._search_fulltext(query, filters)

        if not results and self._emb_enabled and query.strip():
            logger.info(
                f"[Retriever] Full-text → 0 résultats. "
                f"Fallback embeddings pour '{query[:50]}'"
            )
            results = self.search_embeddings(query, filters)

        return results

    # ================================================================== #
    #  Full-text PostgreSQL GIN                                           #
    # ================================================================== #
    def _search_fulltext(self, query: str, filters: Optional[Dict] = None) -> List[Dict]:
        """Recherche full-text pure (appelée par search())."""
        filters = filters or {}
        conn    = self._get_conn()
        try:
            where:  List[str] = []
            params: List      = []

            if query.strip():
                where.append(
                    "to_tsvector('english', title || ' ' || COALESCE(abstract, '')) "
                    "@@ plainto_tsquery('english', %s)"
                )
                params.append(query)

            def _add(col, op, val):
                where.append(f"{col} {op} %s")
                params.append(val)

            if filters.get("pillar"):
                _add("pillar", "=", filters["pillar"])
            if filters.get("region"):
                _add("region", "=", filters["region"])
            if filters.get("is_arabic") is not None:
                _add("is_arabic_focused", "=", bool(filters["is_arabic"]))
            if filters.get("year_from"):
                _add("publication_year", ">=", int(filters["year_from"]))
            if filters.get("year_to"):
                _add("publication_year", "<=", int(filters["year_to"]))
            if filters.get("topic"):
                _add("primary_topic", "ILIKE", f"%{filters['topic']}%")

            where_sql = ("WHERE " + " AND ".join(where)) if where else ""

            if query.strip():
                score_expr   = (
                    "ts_rank(to_tsvector('english', title || ' ' || COALESCE(abstract,'')), "
                    "plainto_tsquery('english', %s)) "
                    "+ CASE WHEN title ILIKE %s THEN 0.3 ELSE 0 END"
                )
                score_params = [query, f"%{query}%"]
            else:
                score_expr   = "COALESCE(citations_count, 0)::float / 10000"
                score_params = []

            sql = f"""
                SELECT
                    id, title, abstract, authors, keywords,
                    publication_year, source, doi, url,
                    is_arabic_focused, primary_topic, pillar, region,
                    citations_count,
                    ({score_expr}) AS score
                FROM articles
                {where_sql}
                ORDER BY score DESC
                LIMIT %s
            """
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                cur.execute(sql, score_params + params + [self.top_k])
                rows = cur.fetchall()
            logger.info(f"[Retriever] FTS '{query[:50]}' → {len(rows)} articles")
            return [dict(r) for r in rows]

        except Exception as e:
            logger.error(f"[Retriever] _search_fulltext: {e}")
            try: conn.rollback()
            except Exception: pass
            return []
        finally:
            self._put_conn(conn)

    # ================================================================== #
    #  FALLBACK EMBEDDINGS — Sentence-Transformers                        #
    # ================================================================== #
    def search_embeddings(
        self,
        query: str,
        filters: Optional[Dict] = None,
        top_k: Optional[int] = None,
    ) -> List[Dict]:
        """
        Recherche par similarité cosinus via Sentence-Transformers.

        Stratégie :
          - Charge le modèle une seule fois (lazy, thread-safe)
          - Charge/crée le cache d'embeddings (NPZ) une seule fois
          - Calcule la similarité cosinus entre la requête et tous les abstracts
          - Récupère les top-K articles depuis PostgreSQL par leurs IDs
          - Applique les filtres (région, pilier, etc.)

        Le cache NPZ est créé automatiquement au premier appel si absent.
        """
        if not self._emb_enabled:
            return []

        top_k     = top_k or self._emb_top_k
        filters   = filters or {}

        try:
            model = self._load_embedding_model()
            if model is None:
                return []

            matrix, ids = self._load_embedding_cache(model)
            if matrix is None or len(ids) == 0:
                return []

            # ── Embedding de la requête ──────────────────────────────
            q_vec = model.encode([query], normalize_embeddings=True)[0]  # (384,)

            # ── Similarité cosinus (matrix déjà normalisée) ──────────
            scores = matrix @ q_vec                                       # (N,)

            # ── Seuil minimum de similarité ──────────────────────────
            mask      = scores >= self._emb_min_score
            candidates = np.where(mask)[0]

            if len(candidates) == 0:
                logger.info(
                    f"[Retriever] Embeddings '{query[:40]}' → "
                    f"0 articles au-dessus du seuil {self._emb_min_score}"
                )
                return []

            # ── Top-K indices triés ───────────────────────────────────
            top_idx   = candidates[np.argsort(scores[candidates])[::-1][:top_k * 3]]
            # Conversion numpy → int Python pour psycopg2
            top_ids   = [int(ids[i]) for i in top_idx]
            top_scores = {int(ids[i]): float(scores[i]) for i in top_idx}

            # ── Récupération depuis PostgreSQL avec filtres ───────────
            articles = self._fetch_by_ids(top_ids, filters, top_scores, top_k)

            logger.info(
                f"[Retriever] Embeddings '{query[:40]}' → {len(articles)} articles "
                f"(seuil={self._emb_min_score})"
            )
            return articles

        except Exception as e:
            logger.error(f"[Retriever] search_embeddings: {e}")
            return []

    def _load_embedding_model(self):
        """Charge le modèle Sentence-Transformers une seule fois (lazy + thread-safe)."""
        if self._emb_model is not None:
            return self._emb_model

        with self._emb_lock:
            if self._emb_model is not None:   # double-check après lock
                return self._emb_model
            try:
                from sentence_transformers import SentenceTransformer
                logger.info(f"[Retriever] Chargement modèle embeddings : {self._emb_model_name}")
                self._emb_model = SentenceTransformer(self._emb_model_name)
                logger.info("[Retriever] Modèle embeddings prêt")
            except ImportError:
                logger.warning(
                    "[Retriever] sentence-transformers non installé. "
                    "Fallback embeddings désactivé. "
                    "Installez : pip install sentence-transformers"
                )
                self._emb_enabled = False
                return None
            except Exception as e:
                logger.error(f"[Retriever] Chargement modèle échoué: {e}")
                return None
        return self._emb_model

    def _load_embedding_cache(self, model):
        """
        Charge ou crée le cache d'embeddings NPZ.
        Format : { 'matrix': (N, 384) float32, 'ids': (N,) int }
        Retourne (matrix_normalisée, ids_list).
        """
        if self._emb_matrix is not None:
            return self._emb_matrix, self._emb_ids

        with self._emb_lock:
            if self._emb_matrix is not None:
                return self._emb_matrix, self._emb_ids

            cache_path = os.path.abspath(self._emb_cache_path)
            os.makedirs(os.path.dirname(cache_path), exist_ok=True)

            # ── Charge le cache existant ─────────────────────────────
            if os.path.exists(cache_path):
                try:
                    data = np.load(cache_path, allow_pickle=False)
                    matrix = data["matrix"].astype(np.float32)
                    # Conversion numpy → int Python pour psycopg2
                    ids    = [int(i) for i in data["ids"]]
                    # Normalise si pas encore fait
                    norms  = np.linalg.norm(matrix, axis=1, keepdims=True)
                    norms[norms == 0] = 1
                    matrix = matrix / norms
                    self._emb_matrix = matrix
                    self._emb_ids    = ids
                    logger.info(
                        f"[Retriever] Cache embeddings chargé : "
                        f"{len(ids)} articles depuis {cache_path}"
                    )
                    return self._emb_matrix, self._emb_ids
                except Exception as e:
                    logger.warning(f"[Retriever] Cache corrompu, recréation : {e}")

            # ── Crée le cache depuis PostgreSQL ──────────────────────
            logger.info(
                "[Retriever] Création du cache embeddings "
                "(première exécution, peut prendre quelques minutes)..."
            )
            conn = self._get_conn()
            try:
                with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                    cur.execute(
                        "SELECT id, title, COALESCE(abstract, '') AS abstract "
                        "FROM articles ORDER BY id"
                    )
                    rows = cur.fetchall()
            except Exception as e:
                logger.error(f"[Retriever] Lecture articles pour embeddings: {e}")
                self._put_conn(conn)
                return None, []
            finally:
                self._put_conn(conn)

            if not rows:
                return None, []

            # Conversion numpy → int Python pour psycopg2
            ids   = [int(r["id"]) for r in rows]
            texts = [f"{r['title']} {r['abstract'][:300]}" for r in rows]

            # Encode par batch de 256 (économie mémoire)
            logger.info(f"[Retriever] Encodage de {len(texts)} articles...")
            matrix = model.encode(
                texts,
                batch_size=256,
                normalize_embeddings=True,
                show_progress_bar=False,
            ).astype(np.float32)

            # Sauvegarde du cache
            try:
                np.savez_compressed(
                    cache_path,
                    matrix=matrix,
                    ids=np.array(ids, dtype=np.int64),  # Type explicite
                )
                logger.info(f"[Retriever] Cache embeddings sauvegardé : {cache_path}")
            except Exception as e:
                logger.warning(f"[Retriever] Sauvegarde cache échouée: {e}")

            self._emb_matrix = matrix
            self._emb_ids    = ids
            return self._emb_matrix, self._emb_ids

    def _fetch_by_ids(
        self,
        article_ids: List[int],
        filters: Dict,
        scores: Dict[int, float],
        top_k: int,
    ) -> List[Dict]:
        """
        Récupère les articles par IDs depuis PostgreSQL et applique les filtres.
        Injecte le score de similarité cosinus dans chaque résultat.
        """
        if not article_ids:
            return []

        # ✅ FIX CRITIQUE : Convertir numpy.int32/int64 → int Python natif
        # psycopg2 ne sait pas adapter les types numpy vers SQL
        article_ids_native = [int(i) for i in article_ids]

        conn = self._get_conn()
        try:
            # Conditions filtres optionnels
            filter_parts: List[str] = ["id = ANY(%s)"]
            filter_params: List     = [article_ids_native]  # ← Utiliser la liste convertie

            if filters.get("pillar"):
                filter_parts.append("pillar = %s")
                filter_params.append(filters["pillar"])
            if filters.get("region"):
                filter_parts.append("region = %s")
                filter_params.append(filters["region"])
            if filters.get("is_arabic") is not None:
                filter_parts.append("is_arabic_focused = %s")
                filter_params.append(bool(filters["is_arabic"]))
            if filters.get("year_from"):
                filter_parts.append("publication_year >= %s")
                filter_params.append(int(filters["year_from"]))
            if filters.get("year_to"):
                filter_parts.append("publication_year <= %s")
                filter_params.append(int(filters["year_to"]))

            sql = f"""
                SELECT
                    id, title, abstract, authors, keywords,
                    publication_year, source, doi, url,
                    is_arabic_focused, primary_topic, pillar, region,
                    citations_count
                FROM articles
                WHERE {' AND '.join(filter_parts)}
            """
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                cur.execute(sql, filter_params)
                rows = cur.fetchall()

            # Injecte score de similarité + trie + limite
            results = []
            for r in rows:
                d = dict(r)
                # Conversion sécurisée de l'ID pour l'accès au dict scores
                d["score"] = scores.get(int(d["id"]), 0.0)
                d["retrieval_method"] = "embeddings"
                results.append(d)

            results.sort(key=lambda x: x["score"], reverse=True)
            return results[:top_k]

        except Exception as e:
            logger.error(f"[Retriever] _fetch_by_ids: {e}")
            try: conn.rollback()
            except Exception: pass
            return []
        finally:
            self._put_conn(conn)

    # ================================================================== #
    #  Entités nommées — Agent 1                                          #
    # ================================================================== #
    def search_entities(
        self,
        query: str,
        entity_types: Optional[List[str]] = None,
        top_k: int = 8,
    ) -> List[Dict]:
        """Recherche dans extracted_entities. Colonnes introspectées."""
        keywords = [w for w in query.split() if len(w.strip()) > 3]
        if not query.strip() or not keywords:
            return []

        conn = self._get_conn()
        try:
            cols = _get_table_columns(conn, "extracted_entities")
            if not cols:
                return []

            text_col = next(
                (c for c in ["normalized_text", "entity_text", "text", "name"] if c in cols),
                None,
            )
            if not text_col:
                logger.warning(f"[Retriever] Aucune colonne texte dans extracted_entities: {cols}")
                return []

            want         = ["entity_text", "normalized_text", "entity_type",
                            "confidence", "source_field", "model_used"]
            select_parts = [f"ee.{c}" for c in want if c in cols]

            if "entity_text" not in cols and "text" in cols:
                select_parts.append("ee.text AS entity_text")
            if "normalized_text" not in cols and text_col in cols:
                select_parts.append(f"ee.{text_col} AS normalized_text")

            select_parts += [
                "a.id AS article_id", "a.title AS article_title",
                "a.publication_year",  "a.region", "a.primary_topic",
            ]

            text_cond   = " OR ".join([f"ee.{text_col} ILIKE %s"] * len(keywords))
            text_params = [f"%{kw}%" for kw in keywords]

            type_cond   = ""
            type_params = []
            if entity_types and "entity_type" in cols:
                ph          = ", ".join(["%s"] * len(entity_types))
                type_cond   = f"AND ee.entity_type IN ({ph})"
                type_params = list(entity_types)

            order_by = "ee.confidence DESC" if "confidence" in cols else "ee.id"
            join_sql = (
                "JOIN articles a ON ee.article_id = a.id"
                if "article_id" in cols
                else "CROSS JOIN (SELECT NULL::int AS id, NULL AS title, "
                     "NULL::int AS publication_year, NULL AS region, NULL AS primary_topic) a"
            )

            sql = f"""
                SELECT {', '.join(select_parts)}
                FROM extracted_entities ee
                {join_sql}
                WHERE ({text_cond})
                {type_cond}
                ORDER BY {order_by}
                LIMIT %s
            """
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                cur.execute(sql, text_params + type_params + [top_k])
                rows = cur.fetchall()
            logger.debug(f"[Retriever] Entités '{query[:40]}' → {len(rows)}")
            return [dict(r) for r in rows]

        except Exception as e:
            logger.warning(f"[Retriever] search_entities: {e}")
            try: conn.rollback()
            except Exception: pass
            return []
        finally:
            self._put_conn(conn)

    # ================================================================== #
    #  Relations sémantiques — Agent 1                                    #
    # ================================================================== #
    def search_relations(
        self,
        query: str,
        relation_types: Optional[List[str]] = None,
        top_k: int = 5,
    ) -> List[Dict]:
        """Recherche dans extracted_relations avec introspection de schéma."""
        keywords = [w for w in query.split() if len(w.strip()) > 3]
        if not query.strip() or not keywords:
            return []

        conn = self._get_conn()
        try:
            rel_cols = _get_table_columns(conn, "extracted_relations")
            ent_cols = _get_table_columns(conn, "extracted_entities")
            if not rel_cols or not ent_cols:
                return []

            text_col = next(
                (c for c in ["normalized_text", "entity_text", "text", "name"] if c in ent_cols),
                None,
            )
            if not text_col:
                return []

            kw_cond   = " OR ".join(
                [f"(subj.{text_col} ILIKE %s OR obj.{text_col} ILIKE %s)"] * len(keywords)
            )
            kw_params = []
            for kw in keywords:
                kw_params.extend([f"%{kw}%", f"%{kw}%"])

            type_cond   = ""
            type_params = []
            if relation_types and "relation_type" in rel_cols:
                ph          = ", ".join(["%s"] * len(relation_types))
                type_cond   = f"AND er.relation_type IN ({ph})"
                type_params = list(relation_types)

            order_by = "er.confidence DESC" if "confidence" in rel_cols else "er.id"

            sql = f"""
                SELECT
                    er.relation_type, er.confidence,
                    subj.{text_col} AS subject_text,
                    subj.entity_type AS subject_type,
                    obj.{text_col}   AS object_text,
                    obj.entity_type  AS object_type,
                    a.id             AS article_id,
                    a.title          AS article_title,
                    a.publication_year, a.region
                FROM extracted_relations er
                JOIN extracted_entities subj ON er.subject_id = subj.id
                JOIN extracted_entities obj  ON er.object_id  = obj.id
                JOIN articles           a    ON er.article_id = a.id
                WHERE ({kw_cond})
                {type_cond}
                ORDER BY {order_by}
                LIMIT %s
            """
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                cur.execute(sql, kw_params + type_params + [top_k])
                rows = cur.fetchall()
            logger.debug(f"[Retriever] Relations '{query[:40]}' → {len(rows)}")
            return [dict(r) for r in rows]

        except Exception as e:
            logger.warning(f"[Retriever] search_relations: {e}")
            try: conn.rollback()
            except Exception: pass
            return []
        finally:
            self._put_conn(conn)

    # ================================================================== #
    #  Contexte statistique — Agent 2                                     #
    # ================================================================== #
    def get_stats_context(self, query: str, filters: Optional[Dict] = None) -> Dict:
        """Charge les sorties CSV/JSON de l'Agent 2 selon les keywords YAML."""
        filters  = filters or {}
        context  = {}
        query_lc = query.lower()
        outputs  = os.path.abspath(self._agent2_dir)

        if not os.path.isdir(outputs):
            logger.warning(f"[Retriever] Agent2 outputs introuvable: {outputs}")
            return context

        def _read_csv(filename: str) -> Optional[pd.DataFrame]:
            path = os.path.join(outputs, filename)
            if not os.path.exists(path):
                return None
            try:
                return pd.read_csv(path)
            except Exception as e:
                logger.warning(f"[Retriever] Lecture {filename}: {e}")
                return None

        df = _read_csv(self._csv_descriptive)
        if df is not None:
            if filters.get("region") and "region" in df.columns:
                df = df[df["region"] == filters["region"]]
            if filters.get("pillar") and "pillar" in df.columns:
                df = df[df["pillar"] == filters["pillar"]]
            context["descriptive_stats"] = df.head(10).to_dict(orient="records")

        if self._kw_trend and any(kw in query_lc for kw in self._kw_trend):
            df = _read_csv(self._csv_temporal)
            if df is not None:
                if filters.get("year_from") and "publication_year" in df.columns:
                    df = df[df["publication_year"] >= filters["year_from"]]
                context["temporal_trends"] = df.tail(10).to_dict(orient="records")

        if self._kw_compare and any(kw in query_lc for kw in self._kw_compare):
            df = _read_csv(self._csv_comparative)
            if df is not None:
                context["comparative_analysis"] = df.head(10).to_dict(orient="records")

        if self._kw_cluster and any(kw in query_lc for kw in self._kw_cluster):
            df = _read_csv(self._csv_clusters)
            if df is not None:
                context["clusters"] = df.head(8).to_dict(orient="records")

        stats_dir   = os.path.join(outputs, self._csv_stats_dir)
        stats_files = glob.glob(os.path.join(stats_dir, "*.json"))
        if stats_files and self._kw_stats and any(kw in query_lc for kw in self._kw_stats):
            results = []
            for sf in stats_files[:3]:
                try:
                    with open(sf, "r", encoding="utf-8") as f:
                        results.append(_json.load(f))
                except Exception:
                    pass
            if results:
                context["statistical_tests"] = results

        logger.debug(f"[Retriever] Contexte Agent2: {list(context.keys())}")
        return context

    # ================================================================== #
    #  Pipeline enrichi complet                                           #
    # ================================================================== #
    def get_sources_enriched(
        self,
        query: str,
        filters: Optional[Dict] = None,
    ) -> Dict:
        """Articles (full-text + fallback embeddings) + entités + relations + stats."""
        filters  = filters or {}
        query_lc = query.lower()

        # search() gère automatiquement le fallback embeddings
        articles = self.search(query, filters)

        entity_types = None
        if self._kw_entity and any(kw in query_lc for kw in self._kw_entity):
            entity_types = ["ORG", "MODEL", "DATASET", "PRODUCT"]
        elif self._kw_person and any(kw in query_lc for kw in self._kw_person):
            entity_types = ["PERSON", "ORG"]

        entities  = self.search_entities(query, entity_types=entity_types, top_k=6)

        relations = []
        if self._kw_relation and any(kw in query_lc for kw in self._kw_relation):
            relations = self.search_relations(
                query, relation_types=["COLLABORATION", "AFFILIATION"], top_k=4,
            )

        stats_ctx = self.get_stats_context(query, filters)

        return {
            "articles":  articles,
            "entities":  entities,
            "relations": relations,
            "stats_ctx": stats_ctx,
        }

    # ================================================================== #
    #  Stats corpus                                                        #
    # ================================================================== #
    def corpus_stats(self) -> Dict:
        conn = None
        try:
            conn = self._get_conn()
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                cur.execute("""
                    SELECT
                        COUNT(*)                                            AS total,
                        SUM(CASE WHEN is_arabic_focused THEN 1 ELSE 0 END) AS arabic,
                        MIN(publication_year)                               AS year_min,
                        MAX(publication_year)                               AS year_max,
                        COUNT(DISTINCT primary_topic)                       AS topics,
                        COUNT(DISTINCT region)                              AS regions
                    FROM articles
                """)
                return dict(cur.fetchone())
        except Exception as e:
            logger.error(f"[Retriever] corpus_stats: {e}")
            return self._fallback_stats
        finally:
            self._put_conn(conn)

    def close(self):
        try:
            _get_pool().closeall()
        except Exception:
            pass