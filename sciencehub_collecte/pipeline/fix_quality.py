"""
fix_quality.py — Version production
Correctifs robustes pour garantir la qualité des données
"""

import logging
import os
from database_postgresql import Database

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def apply_fixes():
    window_hours = int(os.getenv("PIPELINE_WINDOW_HOURS", 0))

    db = Database()
    conn = db.get_connection()
    cur = conn.cursor()

    try:
        logger.info("🔧 APPLICATION DES CORRECTIFS DE QUALITÉ (MODE PROD)")

        # ============================================================
        # 1️⃣ Suppression doublons SemanticScholar
        # ============================================================
        logger.info("\n1️⃣ Suppression doublons SemanticScholar...")
        cur.execute(f"""
            DELETE FROM articles
            WHERE is_duplicate = TRUE
              AND source = 'SemanticScholar'
              {f"AND collected_date >= NOW() - INTERVAL '{window_hours} hours'" if window_hours else ""}
        """)
        deleted_semantic = cur.rowcount
        logger.info(f"   ✅ {deleted_semantic} doublons supprimés")

        # ============================================================
        # 2️⃣ Correction ERIC (années invalides)
        # ============================================================
        logger.info("\n2️⃣ Correction années ERIC invalides...")
        cur.execute(f"""
            UPDATE articles
            SET publication_date = '2020-01-01',
                publication_year = 2020
            WHERE source = 'ERIC'
              AND (
                    publication_year IS NULL
                    OR publication_year < 2010
                    OR publication_year > EXTRACT(YEAR FROM NOW())
              )
              {f"AND collected_date >= NOW() - INTERVAL '{window_hours} hours'" if window_hours else ""}
        """)
        fixed_eric = cur.rowcount
        logger.info(f"   ✅ {fixed_eric} années corrigées")

        # ============================================================
        # 3️⃣ Topics par défaut
        # ============================================================
        logger.info("\n3️⃣ Attribution topic par défaut...")
        cur.execute(f"""
            UPDATE articles
            SET primary_topic = 'General Research'
            WHERE primary_topic IS NULL
            {f"AND collected_date >= NOW() - INTERVAL '{window_hours} hours'" if window_hours else ""}
        """)
        fixed_topics = cur.rowcount
        logger.info(f"   ✅ {fixed_topics} topics attribués")

        # ============================================================
        # 4️⃣ Région / pays par défaut
        # ============================================================
        logger.info("\n4️⃣ Attribution région par défaut...")
        cur.execute(f"""
            UPDATE articles
            SET country_affiliations = ARRAY['International'],
                region = 'International'
            WHERE (country_affiliations IS NULL OR array_length(country_affiliations, 1) IS NULL)
            {f"AND collected_date >= NOW() - INTERVAL '{window_hours} hours'" if window_hours else ""}
        """)
        fixed_geo = cur.rowcount
        logger.info(f"   ✅ {fixed_geo} pays/régions attribués")

        # ============================================================
        # 5️⃣ Suppression doublons restants
        # ============================================================
        logger.info("\n5️⃣ Suppression doublons restants...")
        cur.execute(f"""
            DELETE FROM articles
            WHERE is_duplicate = TRUE
              AND source NOT IN ('ACL', 'arXiv')
              {f"AND collected_date >= NOW() - INTERVAL '{window_hours} hours'" if window_hours else ""}
        """)
        deleted_rest = cur.rowcount
        logger.info(f"   ✅ {deleted_rest} doublons supprimés")

        # ============================================================
        # 6️⃣ publication_year NULL → basé sur date
        # ============================================================
        logger.info("\n6️⃣ Correction années NULL...")
        cur.execute(f"""
            UPDATE articles
            SET publication_year = EXTRACT(YEAR FROM publication_date)::INTEGER
            WHERE publication_year IS NULL
            {f"AND collected_date >= NOW() - INTERVAL '{window_hours} hours'" if window_hours else ""}
        """)
        fixed_null_years = cur.rowcount
        logger.info(f"   ✅ {fixed_null_years} années NULL corrigées")

        # ============================================================
        # 7️⃣ Correction dates futures (SAFE — sans perte)
        # ============================================================
        logger.info("\n7️⃣ Correction dates futures (safe clamp)...")
        cur.execute(f"""
            UPDATE articles
            SET publication_date = LEAST(publication_date, NOW()),
                publication_year = LEAST(
                    publication_year,
                    EXTRACT(YEAR FROM NOW())::INTEGER
                )
            WHERE publication_date > NOW()
            {f"AND collected_date >= NOW() - INTERVAL '{window_hours} hours'" if window_hours else ""}
        """)
        fixed_future = cur.rowcount
        logger.info(f"   ✅ {fixed_future} dates futures corrigées")

        # ============================================================
        # 8️⃣ Synchronisation year <-> date (CRITIQUE)
        # ============================================================
        logger.info("\n8️⃣ Synchronisation publication_year ↔ publication_date...")
        cur.execute(f"""
            UPDATE articles
            SET publication_year = EXTRACT(YEAR FROM publication_date)::INTEGER
            WHERE publication_year IS DISTINCT FROM EXTRACT(YEAR FROM publication_date)::INTEGER
            {f"AND collected_date >= NOW() - INTERVAL '{window_hours} hours'" if window_hours else ""}
        """)
        fixed_sync = cur.rowcount
        logger.info(f"   ✅ {fixed_sync} incohérences corrigées")

        # ============================================================
        # COMMIT GLOBAL (transaction unique)
        # ============================================================
        conn.commit()

        # ============================================================
        # LOG FINAL
        # ============================================================
        logger.info("\n" + "=" * 80)
        logger.info("✅ CORRECTIFS APPLIQUÉS AVEC SUCCÈS (PRODUCTION)")
        logger.info("=" * 80)
        logger.info(f"   Doublons supprimés    : {deleted_semantic + deleted_rest}")
        logger.info(f"   ERIC corrigés         : {fixed_eric}")
        logger.info(f"   Années NULL corrigées : {fixed_null_years}")
        logger.info(f"   Dates futures fixées  : {fixed_future}")
        logger.info(f"   Sync year/date        : {fixed_sync}")
        logger.info(f"   Topics attribués      : {fixed_topics}")
        logger.info(f"   Géographie complétée  : {fixed_geo}")
        logger.info("=" * 80)

    except Exception as e:
        conn.rollback()
        logger.error(f"❌ ERREUR — rollback effectué : {e}")

    finally:
        conn.close()


if __name__ == "__main__":
    apply_fixes()