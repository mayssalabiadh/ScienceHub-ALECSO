"""
ScienceHub ALECSO - Agent 1 : Tests d'intégration
Nécessite PostgreSQL configuré dans .env
Lancer : pytest -m integration -v
"""

from pathlib import Path
import sys

import pytest
_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

@pytest.mark.integration
class TestAgent1Integration:

    def test_1_db_connection(self):
        """La connexion PostgreSQL fonctionne."""
        from database.db import test_connection
        assert test_connection() is True

    def test_2_articles_exist(self):
        """La table articles contient bien des données."""
        from database.db import get_cursor
        with get_cursor() as cur:
            cur.execute("SELECT COUNT(*) as total FROM articles")
            result = cur.fetchone()
        assert result["total"] > 0
        print(f"\n   → {result['total']} articles en base")

    def test_3_agent1_tables_exist(self):
        """Les tables Agent 1 ont bien été créées (schema.sql)."""
        from database.db import get_cursor
        tables = ["extracted_entities", "extracted_relations", "extraction_logs"]
        with get_cursor() as cur:
            for table in tables:
                cur.execute(
                    "SELECT EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name=%s)",
                    (table,)
                )
                exists = cur.fetchone()["exists"]
                assert exists, f"Table '{table}' manquante → lancer schema.sql"

    def test_4_process_3_articles(self):
        """Traite 3 articles et vérifie qu'il n'y a pas d'erreurs."""
        from agents.agent1_extraction.entity_extraction import EntityExtractor
        extractor = EntityExtractor.from_config("config/agent1.yaml")
        articles  = extractor._fetch_articles(only_unprocessed=False)

        assert len(articles) >= 3, "Pas assez d'articles en base"

        ids = [a["id"] for a in articles[:3]]
        report = extractor.run(article_ids=ids, only_unprocessed=False)

        print(f"\n   → Rapport : {report}")
        assert report["total"] == 3
        assert report["failed"] == 0

    def test_5_entities_saved(self):
        """Des entités ont bien été sauvegardées après traitement."""
        from database.db import get_cursor
        with get_cursor() as cur:
            cur.execute("SELECT COUNT(*) as total FROM extracted_entities")
            result = cur.fetchone()
        assert result["total"] > 0
        print(f"\n   → {result['total']} entités extraites")

    def test_6_logs_saved(self):
        """Les logs d'extraction sont bien enregistrés."""
        from database.db import get_cursor
        with get_cursor() as cur:
            cur.execute(
                "SELECT status, COUNT(*) as n FROM extraction_logs GROUP BY status"
            )
            rows = cur.fetchall()
        print(f"\n   → Logs : {[dict(r) for r in rows]}")
        assert len(rows) > 0