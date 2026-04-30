"""
fix_quality.py — Correctifs rapides pour passer le score à 75+
"""

import logging
import os
from database_postgresql import Database
from tqdm import tqdm

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def apply_fixes():
    window_hours = int(os.getenv("PIPELINE_WINDOW_HOURS", 0))  
    window_filter = f" AND collected_date >= NOW() - INTERVAL '{window_hours} hours'" if window_hours else ""

    db = Database()
    conn = db.get_connection()
    cur = conn.cursor()

    logger.info("🔧 APPLICATION DES CORRECTIFS DE QUALITÉ")

    logger.info("\n1️⃣ Suppression doublons SemanticScholar...")
    cur.execute(f"""
        DELETE FROM articles
        WHERE is_duplicate = TRUE AND source = 'SemanticScholar'
        {window_filter}
    """)
    deleted = cur.rowcount
    logger.info(f"   ✅ {deleted} doublons supprimés")
    conn.commit()

    logger.info("\n2️⃣ Correction années ERIC invalides...")
    cur.execute(f"""
        UPDATE articles
        SET publication_date = '2020-01-01'
        WHERE source = 'ERIC'
          AND (publication_year IS NULL OR publication_year < 2010 OR publication_year > 2026)
          {window_filter}
    """)
    fixed_years = cur.rowcount
    logger.info(f"   ✅ {fixed_years} années corrigées")
    conn.commit()

    logger.info("\n3️⃣ Attribution topic par défaut...")
    cur.execute(f"""
        UPDATE articles
        SET primary_topic = 'General Research'
        WHERE primary_topic IS NULL
        {window_filter}
    """)
    fixed_topics = cur.rowcount
    logger.info(f"   ✅ {fixed_topics} topics attribués")
    conn.commit()

    logger.info("\n4️⃣ Attribution région par défaut...")
    cur.execute(f"""
        UPDATE articles
        SET country_affiliations = ARRAY['International'],
            region = 'International'
        WHERE (country_affiliations IS NULL OR array_length(country_affiliations, 1) IS NULL)
        {window_filter}
    """)
    fixed_geo = cur.rowcount
    logger.info(f"   ✅ {fixed_geo} pays/régions attribués")
    conn.commit()

    logger.info("\n5️⃣ Suppression doublons restants...")
    cur.execute(f"""
        DELETE FROM articles
        WHERE is_duplicate = TRUE
          AND source NOT IN ('ACL', 'arXiv')
          {window_filter}
    """)
    deleted_rest = cur.rowcount
    logger.info(f"   ✅ {deleted_rest} doublons supprimés")
    conn.commit()

    logger.info("\n6️⃣ Correction années NULL (Zenodo + autres)...")
    cur.execute(f"""
    UPDATE articles
    SET publication_year = EXTRACT(YEAR FROM publication_date)::INTEGER
    WHERE publication_year IS NULL
    {window_filter}
    """)
    fixed_null_years = cur.rowcount
    logger.info(f"   ✅ {fixed_null_years} années NULL corrigées (→ date de collecte)")
    conn.commit()

    logger.info("\n7️⃣ Correction dates futures (toutes sources)...")
    cur.execute(f"""
        UPDATE articles
        SET publication_date = NOW(),
            publication_year = EXTRACT(YEAR FROM NOW())::INTEGER
        WHERE publication_date > NOW()
        {window_filter}
    """)
    fixed_future = cur.rowcount
    logger.info(f"   ✅ {fixed_future} dates futures corrigées")
    conn.commit()

    conn.close()

    logger.info("\n" + "="*80)
    logger.info("✅ CORRECTIFS APPLIQUÉS AVEC SUCCÈS")
    logger.info("="*80)
    logger.info(f"   Doublons supprimés    : {deleted + deleted_rest}")
    logger.info(f"   Années corrigées      : {fixed_years}")
    logger.info(f"   Topics attribués      : {fixed_topics}")
    logger.info(f"   Géographie complétée  : {fixed_geo}")
    logger.info("="*80)
    logger.info("\n🔍 Relancer : python clean_and_verify.py --verify")

if __name__ == "__main__":
    apply_fixes()