"""Gestion PostgreSQL - ScienceHub ALECSO"""

import psycopg2
from psycopg2.extras import execute_values, RealDictCursor
import json
from datetime import datetime, date
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from config.config_pipeline import POSTGRES_CONFIG

logger = logging.getLogger(__name__)


class Database:
    def __init__(self):
        self.config = POSTGRES_CONFIG
        self.init_database()

    def get_connection(self):
        return psycopg2.connect(**self.config)

    def init_database(self, schema_dir: str = "database"):
        import os
        import glob
        schema_files = sorted(glob.glob(os.path.join(schema_dir, "schema_*.sql")))
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                for schema_file in schema_files:
                    with open(schema_file, 'r', encoding='utf-8') as f:
                        cur.execute(f.read())
        logger.info("✅ Base PostgreSQL initialisée (schémas chargés)")

    def _normalize_publication_date(self, pub_date):
        if not pub_date:
            return None
        try:
            if isinstance(pub_date, date):
                return pub_date
            if isinstance(pub_date, datetime):
                return pub_date.date()
            if isinstance(pub_date, int):
                return date(pub_date, 1, 1) if 1900 < pub_date < 2100 else None
            if isinstance(pub_date, str):
                pub_date = pub_date.strip().replace("-00", "-01")
                if pub_date.isdigit():
                    y = int(pub_date)
                    return date(y, 1, 1) if 1900 < y < 2100 else None
                try:
                    return datetime.strptime(pub_date[:10], "%Y-%m-%d").date()
                except:
                    return None
        except:
            return None

    def save_articles(self, articles: list, source_name: str, pillar: str):
        """
        Sauvegarde les articles en base.
        Retourne (saved, duplicates, saved_ids).
        """
        saved      = 0
        duplicates = 0
        saved_ids  = []

        conn = self.get_connection()
        try:
            for article in articles:
                try:
                    pub_date = self._normalize_publication_date(article.get("date"))

                    with conn.cursor() as cur:
                        # FIX: colonne correcte = publication_date (pas date)
                        cur.execute("""
                            INSERT INTO articles (
                                source, pillar, external_id, title, abstract,
                                authors, keywords, publication_date,
                                url, doi, pdf_url, citations_count, venue,
                                collected_date
                            )
                            VALUES (
                                %(source)s, %(pillar)s, %(external_id)s, %(title)s, %(abstract)s,
                                %(authors)s, %(keywords)s, %(publication_date)s,
                                %(url)s, %(doi)s, %(pdf_url)s, %(citations_count)s, %(venue)s,
                                NOW()
                            )
                            ON CONFLICT (source, external_id) DO NOTHING
                            RETURNING id
                        """, {
                            'source':           source_name,
                            'pillar':           pillar,
                            'external_id':      str(article.get('id', ''))[:255],
                            'title':            (article.get('title') or '')[:2000],
                            'abstract':         article.get('abstract') or '',
                            'authors':          article.get('authors') or '',
                            'keywords':         article.get('keywords') or '',
                            'publication_date': pub_date,
                            'url':              article.get('url') or '',
                            'doi':              article.get('doi') or '',
                            'pdf_url':          article.get('pdf_url') or '',
                            'citations_count':  int(article.get('citations', 0) or 0),
                            'venue':            article.get('venue') or '',
                        })

                        row = cur.fetchone()
                        if row:
                            saved_ids.append(row[0])
                            saved += 1
                        else:
                            duplicates += 1

                    # commit article par article pour éviter InFailedSqlTransaction
                    conn.commit()

                except Exception as e:
                    conn.rollback()  # rollback unitaire — ne pollue pas les suivants
                    logger.warning(
                        f"Insertion échouée ({source_name}): "
                        f"{type(e).__name__}: {e} | "
                        f"titre: {str(article.get('title',''))[:50]}"
                    )
                    duplicates += 1
                    continue

        finally:
            conn.close()

        logger.info(f"{source_name} ({pillar}): {saved} nouveaux, {duplicates} doublons")
        return saved, duplicates, saved_ids

    def save_collection_history(self, source, pillar, last_update_date,
                                collected, saved, duplicates,
                                status, error=None, duration=None):
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO collection_history
                    (source, pillar, articles_collected, articles_saved,
                     articles_duplicates, status, error_message, duration_seconds)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """, (source, pillar, collected, saved, duplicates or 0,
                      status, error, duration))

    def get_last_collection_date(self, source, pillar):
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT collection_date::date FROM collection_history
                    WHERE source = %s AND pillar = %s AND status = 'success'
                    ORDER BY collection_date DESC LIMIT 1
                """, (source, pillar))
                result = cur.fetchone()
                return result[0] if result else None

    def get_stats(self):
        with self.get_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                stats = {}
                cur.execute('SELECT COUNT(*) as total FROM articles')
                stats['total_articles'] = cur.fetchone()['total']
                cur.execute('SELECT pillar, COUNT(*) as count FROM articles GROUP BY pillar ORDER BY count DESC')
                stats['by_pillar'] = {r['pillar']: r['count'] for r in cur.fetchall()}
                cur.execute('SELECT source, COUNT(*) as count FROM articles GROUP BY source ORDER BY count DESC')
                stats['by_source'] = {r['source']: r['count'] for r in cur.fetchall()}
                cur.execute('''
                    SELECT publication_year as year, COUNT(*) as count FROM articles
                    WHERE publication_year IS NOT NULL
                    GROUP BY publication_year ORDER BY publication_year DESC
                ''')
                stats['by_year'] = {r['year']: r['count'] for r in cur.fetchall()}
                cur.execute('''
                    SELECT
                        COUNT(*) FILTER (WHERE is_arabic_focused = TRUE) as arabic_count,
                        COUNT(*) FILTER (WHERE is_arabic_focused = FALSE) as other_count
                    FROM articles
                ''')
                r = cur.fetchone()
                stats['arabic_focus'] = {'arabic': r['arabic_count'], 'other': r['other_count']}
        return stats

    def export_to_csv(self, output_path, filters=None):
        import pandas as pd
        query = "SELECT * FROM articles"
        conditions = []
        if filters:
            if 'pillar' in filters:
                conditions.append(f"pillar = '{filters['pillar']}'")
            if 'source' in filters:
                conditions.append(f"source = '{filters['source']}'")
            if conditions:
                query += " WHERE " + " AND ".join(conditions)
        with self.get_connection() as conn:
            df = pd.read_sql_query(query, conn)
            df.to_csv(output_path, index=False, encoding='utf-8-sig')
        logger.info(f"Export: {len(df)} articles → {output_path}")
        return len(df)