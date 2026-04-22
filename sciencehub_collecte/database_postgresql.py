"""
Gestion PostgreSQL OPTIMISÉE - ScienceHub ALECSO
Version agents NLP/RAG - Schéma simplifié
"""

import psycopg2
from psycopg2.extras import execute_values, RealDictCursor
import json
from datetime import datetime, date
import logging
from config import POSTGRES_CONFIG

logger = logging.getLogger(__name__)


class Database:
    """Gestionnaire PostgreSQL optimisé pour agents NLP/RAG"""

    def __init__(self):
        self.config = POSTGRES_CONFIG
        self.init_database()

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # CONNECTION
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    def get_connection(self):
        """Crée une connexion PostgreSQL"""
        return psycopg2.connect(**self.config)

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # INIT DATABASE - SCHÉMA SIMPLIFIÉ
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    def init_database(self):
        """Initialise le schéma PostgreSQL SIMPLIFIÉ pour agents"""
        
        conn = self.get_connection()
        cursor = conn.cursor()
        
        # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
        # TABLE ARTICLES (schéma optimisé agents NLP/RAG)
        # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS articles (
                -- ═══════════════════════════════════════════════════════
                -- IDENTIFIANTS
                -- ═══════════════════════════════════════════════════════
                id SERIAL PRIMARY KEY,
                external_id VARCHAR(255) NOT NULL,
                source VARCHAR(50) NOT NULL,
                pillar VARCHAR(50) NOT NULL,
                
                -- ═══════════════════════════════════════════════════════
                -- CONTENU (pour RAG/ChatBot/Extraction)
                -- ═══════════════════════════════════════════════════════
                title TEXT NOT NULL,
                abstract TEXT,
                authors TEXT,
                keywords TEXT,
                
                -- ═══════════════════════════════════════════════════════
                -- MÉTADONNÉES TEMPORELLES (pour Analyse/Synthèse)
                -- ═══════════════════════════════════════════════════════
                publication_date DATE,
                publication_year INTEGER GENERATED ALWAYS AS (
                    EXTRACT(YEAR FROM publication_date)
                ) STORED,
                academic_year INTEGER,
                
                -- ═══════════════════════════════════════════════════════
                -- CLASSIFICATION (pour filtrage/clustering)
                -- ═══════════════════════════════════════════════════════
                is_arabic_focused BOOLEAN DEFAULT FALSE,
                primary_topic VARCHAR(100),
                secondary_topics TEXT[],
                region VARCHAR(50),
                country_affiliations TEXT[],
                
                -- ═══════════════════════════════════════════════════════
                -- MÉTRIQUES SIMPLES (pour Analyse)
                -- ═══════════════════════════════════════════════════════
                citations_count INTEGER DEFAULT 0,
                citation_velocity FLOAT,
                num_authors INTEGER,
                
                -- ═══════════════════════════════════════════════════════
                -- TYPE PUBLICATION (pour contexte)
                -- ═══════════════════════════════════════════════════════
                publication_type VARCHAR(50),
                venue VARCHAR(255),
                
                -- ═══════════════════════════════════════════════════════
                -- LIENS & FICHIERS (pour ChatBot/références)
                -- ═══════════════════════════════════════════════════════
                url TEXT,
                doi VARCHAR(255),
                pdf_url TEXT,
                pdf_local_path TEXT,
                pdf_downloaded BOOLEAN DEFAULT FALSE,
                
                -- ═══════════════════════════════════════════════════════
                -- MÉTADONNÉES BRUTES (backup complet)
                -- ═══════════════════════════════════════════════════════
                metadata JSONB,
                
                -- ═══════════════════════════════════════════════════════
                -- TRAÇABILITÉ
                -- ═══════════════════════════════════════════════════════
                collected_date TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                enriched_at TIMESTAMP,
                
                -- ═══════════════════════════════════════════════════════
                -- CONTRAINTES
                -- ═══════════════════════════════════════════════════════
                UNIQUE(source, external_id)
            )
        ''')
        
        # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
        # INDEX ESSENTIELS (performance queries agents)
        # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
        
        # Filtrage source/pilier
        cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_source_pillar 
            ON articles(source, pillar)
        ''')
        
        # Filtrage temporel
        cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_publication_year 
            ON articles(publication_year)
        ''')
        
        # Filtrage arabe
        cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_arabic_focused 
            ON articles(is_arabic_focused)
        ''')
        
        # Filtrage topic
        cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_primary_topic 
            ON articles(primary_topic)
        ''')
        
        # Full-text search (ChatBot)
        cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_title_fulltext 
            ON articles USING GIN(to_tsvector('english', COALESCE(title, '')))
        ''')
        
        cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_abstract_fulltext 
            ON articles USING GIN(to_tsvector('english', COALESCE(abstract, '')))
        ''')
        
        # Métadonnées JSONB (queries flexibles)
        cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_metadata_gin 
            ON articles USING GIN(metadata)
        ''')
        
        # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
        # TABLE COLLECTION_HISTORY (traçabilité collecte)
        # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS collection_history (
                id SERIAL PRIMARY KEY,
                source VARCHAR(50) NOT NULL,
                pillar VARCHAR(50) NOT NULL,
                collection_date TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                articles_collected INTEGER DEFAULT 0,
                articles_saved INTEGER DEFAULT 0,
                status VARCHAR(20) NOT NULL,
                duration_seconds INTEGER
            )
        ''')
        
        cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_collection_date 
            ON collection_history(collection_date DESC)
        ''')
        
        conn.commit()
        conn.close()
        
        logger.info("✅ Base PostgreSQL initialisée (schéma optimisé agents)")

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # NORMALISATION DATE
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    def _normalize_publication_date(self, pub_date):
        """Normalise les dates au format DATE PostgreSQL"""
        
        if not pub_date:
            return None

        try:
            if isinstance(pub_date, date):
                return pub_date

            if isinstance(pub_date, datetime):
                return pub_date.date()

            if isinstance(pub_date, int):
                return date(pub_date, 1, 1)

            if isinstance(pub_date, str):
                pub_date = pub_date.strip().replace("-00", "-01")

                if pub_date.isdigit():
                    return date(int(pub_date), 1, 1)

                try:
                    return datetime.strptime(pub_date[:10], "%Y-%m-%d").date()
                except:
                    return None

        except Exception:
            return None

        return None

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # SAVE ARTICLES (batch optimisé)
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    def save_articles(self, articles, source, pillar, batch_size=500):
        """Sauvegarde batch d'articles"""

        if not articles:
            return 0, 0

        article_rows = []

        for article in articles:
            try:
                pub_date = self._normalize_publication_date(article.get("date"))
                
                authors_str = article.get("authors", "")
                num_authors = len([a.strip() for a in authors_str.split("|") if a.strip()])

                article_rows.append((
                    source,
                    pillar,
                    article.get("id", ""),
                    article.get("title", ""),
                    article.get("abstract", ""),
                    authors_str,
                    article.get("keywords", ""),
                    pub_date,
                    num_authors,
                    article.get("citations", 0),
                    article.get("venue", ""),
                    article.get("url", ""),
                    article.get("doi", ""),
                    article.get("pdf_url", ""),
                    json.dumps(article)
                ))

            except Exception as e:
                logger.warning(f"Article ignoré: {e}")

        insert_sql = """
            INSERT INTO articles
            (source, pillar, external_id, title, abstract, authors, keywords,
             publication_date, num_authors, citations_count, venue,
             url, doi, pdf_url, metadata)
            VALUES %s
            ON CONFLICT (source, external_id) DO NOTHING
        """

        saved = 0
        duplicates = 0

        try:
            with self.get_connection() as conn:
                with conn.cursor() as cur:
                    for i in range(0, len(article_rows), batch_size):
                        batch = article_rows[i:i + batch_size]
                        execute_values(cur, insert_sql, batch)
                        saved += cur.rowcount
                    
                    duplicates = len(article_rows) - saved

        except Exception as e:
            logger.error(f"Erreur batch insert: {e}")
            return 0, 0

        logger.info(f"{source} ({pillar}): {saved} nouveaux, {duplicates} doublons")
        return saved, duplicates

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # COLLECTION HISTORY
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    def save_collection_history(self, source, pillar, last_update_date,
                                collected, saved, duplicates,
                                status, error=None, duration=None):
        """Sauvegarde historique collecte"""
        
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO collection_history
                    (source, pillar, articles_collected, articles_saved, status, duration_seconds)
                    VALUES (%s, %s, %s, %s, %s, %s)
                """, (source, pillar, collected, saved, status, duration))

    def get_last_collection_date(self, source, pillar):
        """Récupère dernière date de collecte"""
        
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT collection_date::date
                    FROM collection_history
                    WHERE source = %s AND pillar = %s AND status = 'success'
                    ORDER BY collection_date DESC
                    LIMIT 1
                """, (source, pillar))
                
                result = cur.fetchone()
                return result[0] if result else None

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # STATS (pour dashboard/monitoring)
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    def get_stats(self):
        """Statistiques globales"""
        
        conn = self.get_connection()
        cursor = conn.cursor(cursor_factory=RealDictCursor)

        stats = {}

        # Total
        cursor.execute('SELECT COUNT(*) as total FROM articles')
        stats['total_articles'] = cursor.fetchone()['total']

        # Par pilier
        cursor.execute('''
            SELECT pillar, COUNT(*) as count
            FROM articles
            GROUP BY pillar
            ORDER BY count DESC
        ''')
        stats['by_pillar'] = {row['pillar']: row['count'] for row in cursor.fetchall()}

        # Par source
        cursor.execute('''
            SELECT source, COUNT(*) as count
            FROM articles
            GROUP BY source
            ORDER BY count DESC
        ''')
        stats['by_source'] = {row['source']: row['count'] for row in cursor.fetchall()}

        # Par année
        cursor.execute('''
            SELECT publication_year as year, COUNT(*) as count
            FROM articles
            WHERE publication_year IS NOT NULL
            GROUP BY publication_year
            ORDER BY publication_year DESC
        ''')
        stats['by_year'] = {row['year']: row['count'] for row in cursor.fetchall()}

        # Focus arabe
        cursor.execute('''
            SELECT
                COUNT(*) FILTER (WHERE is_arabic_focused = TRUE) as arabic_count,
                COUNT(*) FILTER (WHERE is_arabic_focused = FALSE) as other_count
            FROM articles
        ''')
        result = cursor.fetchone()
        stats['arabic_focus'] = {
            'arabic': result['arabic_count'],
            'other': result['other_count']
        }

        # Dernières collectes
        cursor.execute('''
            SELECT source, pillar, collection_date, articles_saved, status
            FROM collection_history
            ORDER BY collection_date DESC
            LIMIT 10
        ''')
        stats['recent_collections'] = cursor.fetchall()

        conn.close()
        return stats

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # EXPORT (pour agents/analyses externes)
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    def export_to_csv(self, output_path, filters=None):
        """Export CSV pour analyse externe"""
        import pandas as pd
        
        query = "SELECT * FROM articles"
        conditions = []
        
        if filters:
            if 'pillar' in filters:
                conditions.append(f"pillar = '{filters['pillar']}'")
            if 'source' in filters:
                conditions.append(f"source = '{filters['source']}'")
            if 'is_arabic_focused' in filters:
                conditions.append(f"is_arabic_focused = {filters['is_arabic_focused']}")
            
            if conditions:
                query += " WHERE " + " AND ".join(conditions)
        
        with self.get_connection() as conn:
            df = pd.read_sql_query(query, conn)
            df.to_csv(output_path, index=False, encoding='utf-8-sig')
        
        logger.info(f"Export: {len(df)} articles → {output_path}")
        return len(df)