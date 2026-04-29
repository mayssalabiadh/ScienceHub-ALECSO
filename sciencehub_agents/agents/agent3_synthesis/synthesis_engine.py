"""
synthesis_engine.py — Orchestrateur Agent 3 v5.0
ScienceHub ALECSO — Système Multi-Agents
Auteur : Mayssa Labiadh — PFE ScienceHub ALECSO
"""
from __future__ import annotations

import json
import logging
import time
from pathlib import Path
from typing import Optional, List, Any

import pandas as pd

logger = logging.getLogger(__name__)

from pathlib import Path
import os

# CHARGEMENT DU FICHIER .ENV 
from dotenv import load_dotenv

# Charger .env depuis la racine du projet
CURRENT_DIR = Path(__file__).resolve().parent
# Remonte de 3 niveaux : agent3_synthesis → agents → sciencehub_agents → ScienceHub/
PROJECT_ROOT = CURRENT_DIR.parent.parent.parent  
env_path = PROJECT_ROOT / ".env"

if env_path.exists():
    load_dotenv(dotenv_path=env_path)
    print(f"✅ .env chargé depuis {env_path}")
else:
    print(f"⚠️ Fichier .env non trouvé à {env_path}")
    # Fallback pour le test local Windows
    os.environ.setdefault("POSTGRES_HOST", "host.docker.internal")

# ══════════════════════════════════════════════════════════════════════════════
# CONNEXION POSTGRESQL
# ══════════════════════════════════════════════════════════════════════════════
def get_db_connection():
    """Établit une connexion PostgreSQL depuis les variables d'environnement."""
    import psycopg2

    # Récupérer les variables 
    host = os.environ.get("POSTGRES_HOST")
    port = os.environ.get("POSTGRES_PORT") 
    dbname = os.environ.get("POSTGRES_DB")
    user = os.environ.get("POSTGRES_USER")
    password = os.environ.get("POSTGRES_PASSWORD")  
    
    # Validation minimale
    if not all([host, port, dbname, user]):
        logger.error("❌ Variables de connexion PostgreSQL manquantes")
        return None
    
    try:
        conn = psycopg2.connect(
            host=host,
            port=int(port),  
            dbname=dbname,
            user=user,
            password=password,
        )
        conn.autocommit = True
        logger.info(f"✓ Connexion PostgreSQL établie ({host}:{port}/{dbname})")
        return conn
    except Exception as e:
        logger.error(f"❌ Échec connexion PostgreSQL : {e}")
        return None


def load_data_from_db(
    year_min: int,
    year_max: int,
    pillars: tuple = ("all",),
    regions: tuple = ("all",),
    topics: tuple = ("all",),
    corpus_type: str = "all",
) -> pd.DataFrame:
    """
    Charge les données depuis PostgreSQL avec filtres dynamiques.
    
    Args:
        year_min: Année minimum
        year_max: Année maximum
        pillars: Tuple de piliers à inclure
        regions: Tuple de régions à inclure
        topics: Tuple de thématiques à inclure
        corpus_type: "all", "arabic", ou "intl"
    
    Returns:
        DataFrame filtré
    """
    conn = get_db_connection()
    if conn is None:
        return pd.DataFrame()
    
    conds = ["publication_year BETWEEN %(y1)s AND %(y2)s"]
    params = {"y1": year_min, "y2": year_max}
    
    if "all" not in pillars:
        conds.append("LOWER(COALESCE(pillar,'sciences')) = ANY(%(pillars)s)")
        params["pillars"] = list(pillars)
    
    if "all" not in regions:
        conds.append("COALESCE(region,'International') = ANY(%(regions)s)")
        params["regions"] = list(regions)
    
    if "all" not in topics:
        conds.append("COALESCE(primary_topic,'General Research') = ANY(%(topics)s)")
        params["topics"] = list(topics)
    
    if corpus_type == "arabic":
        conds.append("is_arabic_focused = TRUE")
    elif corpus_type == "intl":
        conds.append("is_arabic_focused = FALSE")
    
    sql = f"""
        SELECT id, publication_year,
               COALESCE(pillar,'Sciences')               AS pillar,
               COALESCE(primary_topic,'General Research') AS primary_topic,
               COALESCE(region,'International')           AS region,
               COALESCE(country_affiliations, ARRAY[]::text[]) AS country_affiliations,
               is_arabic_focused,
               COALESCE(citations_count,0)                AS citations_count,
               COALESCE(num_authors,1)                    AS num_authors,
               COALESCE(source,'Unknown')                 AS source
        FROM articles
        WHERE {' AND '.join(conds)}
        ORDER BY publication_year
    """
    
    try:
        df = pd.read_sql(sql, conn, params=params)
        conn.close()
        
        if df.empty:
            logger.warning("⚠️ Aucune donnée retournée pour ces filtres")
            return df
        
        # Nettoyage types
        df["is_arabic_focused"] = df["is_arabic_focused"].astype(bool)
        df["citations_count"] = pd.to_numeric(df["citations_count"], errors="coerce").fillna(0).astype(float)
        df["num_authors"] = pd.to_numeric(df["num_authors"], errors="coerce").fillna(1).astype(int)
        df["publication_year"] = pd.to_numeric(df["publication_year"], errors="coerce").fillna(2020).astype(int)
        
        logger.info(f"✓ {len(df):,} articles chargés depuis PostgreSQL")
        return df
        
    except Exception as e:
        logger.error(f"❌ Erreur chargement données : {e}")
        if conn:
            conn.close()
        return pd.DataFrame()


def load_metadata() -> dict:
    """
    Charge les méta-données depuis PostgreSQL (années, piliers, régions, topics).
    
    Returns:
        Dict avec toutes les méta-données
    """
    conn = get_db_connection()
    if conn is None:
        return {}
    
    queries = {
        "year_min": "SELECT MIN(publication_year) AS v FROM articles",
        "year_max": "SELECT MAX(publication_year) AS v FROM articles",
        "total": "SELECT COUNT(*) AS v FROM articles",
        "pillars": "SELECT DISTINCT COALESCE(pillar,'Sciences') AS v FROM articles WHERE pillar IS NOT NULL ORDER BY v",
        "regions": "SELECT DISTINCT COALESCE(region,'International') AS v FROM articles WHERE region IS NOT NULL ORDER BY v",
        "topics": "SELECT DISTINCT COALESCE(primary_topic,'General Research') AS v FROM articles WHERE primary_topic IS NOT NULL ORDER BY v",
        "sources": "SELECT DISTINCT COALESCE(source,'Unknown') AS v FROM articles WHERE source IS NOT NULL ORDER BY v",
        "countries": """SELECT DISTINCT COALESCE(NULLIF(c, ''), 'Unknown') AS v FROM (
        SELECT unnest(country_affiliations) AS c
        FROM articles
        WHERE country_affiliations IS NOT NULL 
        AND country_affiliations != '{}'
        ) sub WHERE c IS NOT NULL AND c != '' ORDER BY v""",
    }
    
    meta = {}
    
    try:
        for key, sql in queries.items():
            df = pd.read_sql(sql, conn)
            if df.empty:
                meta[key] = None
            elif key in ("year_min", "year_max", "total"):
                meta[key] = df.iloc[0, 0]
            else:
                meta[key] = df.iloc[:, 0].tolist()
        
        conn.close()
        logger.info(f"✓ Méta-données chargées ({len(meta)} clés)")
        return meta
        
    except Exception as e:
        logger.error(f"❌ Erreur chargement méta-données : {e}")
        if conn:
            conn.close()
        return {}


# ══════════════════════════════════════════════════════════════════════════════
# CLASSE PRINCIPALE — SynthesisEngine
# ══════════════════════════════════════════════════════════════════════════════
class SynthesisEngine:
    """
    Orchestre la génération de tous les livrables Agent 3.
    Point d'entrée unique pour PDF, PPTX, Dashboard, Insights.
    """

    def __init__(self, config: dict):
        """
        Initialise le moteur de synthèse.
        
        Args:
            config: Dict de configuration (inputs, outputs, generation)
        """
        self.config = config
        self._create_output_dirs()
        logger.info("✓ SynthesisEngine initialisé")

    def _create_output_dirs(self):
        """Crée tous les dossiers de sortie nécessaires."""
        output_paths = self.config.get("outputs", {})
        for path_str in output_paths.values():
            Path(path_str).mkdir(parents=True, exist_ok=True)
        logger.info(f"✓ {len(output_paths)} dossiers outputs créés")

    def load_agent2_results(self) -> dict:
        """
        Charge les résultats JSON de l'Agent 2 (stats, clustering, regression).
        
        Returns:
            Dict avec tous les modules de résultats
        """
        stats_dir = Path(self.config.get("inputs", {}).get(
            "stats_dir", "outputs/agent2/stats"))
        
        results = {}
        modules = ["descriptive", "temporal", "comparative", "clustering", "regression"]
        
        for key in modules:
            p = stats_dir / f"{key}_results.json"
            if p.exists():
                for enc in ("utf-8", "utf-8-sig", "latin-1", "cp1252"):
                    try:
                        with open(p, "r", encoding=enc) as f:
                            results[key] = json.load(f)
                        logger.debug(f"  ✓ {key} chargé")
                        break
                    except (UnicodeDecodeError, json.JSONDecodeError):
                        continue
                else:
                    results[key] = {}
            else:
                logger.warning(f"  ⚠ {p.name} absent")
                results[key] = {}
        
        logger.info(f"✓ Résultats Agent 2 chargés — {len(results)}/{len(modules)} modules")
        return results

    def generate_pdf(
        self,
        df: pd.DataFrame,
        language: str = "fr",
        level: str = "technical",
        include_narrative: bool = False,
        filename: str | None = None,
    ) -> Optional[Path]:
        """
        Génère un rapport PDF complet.
        
        Args:
            df: DataFrame du corpus filtré
            language: Langue cible (fr, en, ar)
            level: "executive" (2-3 pages) ou "technical" (15-30 pages)
            include_narrative: Inclure analyse narrative Claude
            filename: Nom de fichier optionnel
        
        Returns:
            Chemin du PDF généré ou None si erreur
        """
        from .pdf_generator import PDFGenerator
        from .executive_summary import generate_insights_templates
        
        if df.empty:
            logger.warning("⚠️ DataFrame vide — PDF non généré")
            return None
        
        start_time = time.time()
        
        try:
            # Générer stats + insights
            stats = generate_insights_templates(df, language)
            
            # Générer narrative Claude si demandé
            narrative_text = ""
            if include_narrative:
                logger.info("→ Génération analyse narrative Claude...")
                narrative_text = ""  # generate_claude_narrative non implementee
                if narrative_text:
                    logger.info("✓ Analyse narrative générée")
                else:
                    logger.warning("⚠️ Analyse narrative échouée — fallback template")
            
            # Initialiser générateur PDF
            gen = PDFGenerator(
                config=self.config,
                output_dir=Path(self.config.get("outputs", {}).get(
                    "pdf_dir", "outputs/agent3/pdf")),
                translator=None
            )
            
            # Générer PDF
            path = gen.generate(
                df=df,
                stats=stats,
                filters_txt=f"{df['publication_year'].min()}–{df['publication_year'].max()}",
                language=language,
                narrative_text=narrative_text,
                filename=filename
            )
            
            elapsed = time.time() - start_time
            logger.info(f"✓ PDF généré : {path} ({elapsed:.1f}s)")
            return path
            
        except Exception as e:
            logger.error(f"❌ Erreur génération PDF : {e}")
            return None

    def generate_pptx(
        self,
        df: pd.DataFrame,
        language: str = "fr",
        filename: str | None = None,
    ) -> Optional[Path]:
        """
        Génère une présentation PowerPoint complète.
        
        Args:
            df: DataFrame du corpus filtré
            language: Langue cible (fr, en, ar)
            filename: Nom de fichier optionnel
        
        Returns:
            Chemin du PPTX généré ou None si erreur
        """
        from .pptx_generator import PPTXGenerator
        from .executive_summary import generate_insights_templates
        
        if df.empty:
            logger.warning("⚠️ DataFrame vide — PPTX non généré")
            return None
        
        start_time = time.time()
        
        try:
            # Générer stats + insights
            stats = generate_insights_templates(df, language)
            
            # Initialiser générateur PPTX
            gen = PPTXGenerator(
                config=self.config,
                output_dir=Path(self.config.get("outputs", {}).get(
                    "pptx_dir", "outputs/agent3/pptx")),
                translator=None
            )
            
            # Générer PPTX
            path = gen.generate(
                df=df,
                stats=stats,
                filters_txt=f"{df['publication_year'].min()}–{df['publication_year'].max()}",
                language=language,
                filename=filename
            )
            
            elapsed = time.time() - start_time
            logger.info(f"✓ PPTX généré : {path} ({elapsed:.1f}s)")
            return path
            
        except Exception as e:
            logger.error(f"❌ Erreur génération PPTX : {e}")
            return None

    def generate_executive_summary(
        self,
        df: pd.DataFrame,
        language: str = "fr",
        include_narrative: bool = True,
        filename: str | None = None,
    ) -> Optional[Path]:
        """
        Génère un résumé exécutif court (2-3 pages).
        
        Args:
            df: DataFrame du corpus filtré
            language: Langue cible
            include_narrative: Inclure analyse narrative Claude
            filename: Nom de fichier optionnel
        
        Returns:
            Chemin du PDF généré ou None si erreur
        """
        from .executive_summary import ExecutiveSummaryGenerator
        
        if df.empty:
            logger.warning("⚠️ DataFrame vide — Résumé non généré")
            return None
        
        start_time = time.time()
        
        try:
            gen = ExecutiveSummaryGenerator(
                config=self.config,
                output_dir=Path(self.config.get("outputs", {}).get(
                    "summaries_dir", "outputs/agent3/summaries")),
                translator=None
            )
            
            path = gen.generate(
                df=df,
                language=language,
                include_narrative=include_narrative,
                filename=filename
            )
            
            elapsed = time.time() - start_time
            logger.info(f"✓ Résumé exécutif généré : {path} ({elapsed:.1f}s)")
            return path
            
        except Exception as e:
            logger.error(f"❌ Erreur génération résumé : {e}")
            return None

    def generate_regional_profiles(
        self,
        df: pd.DataFrame,
        language: str = "fr",
    ) -> List[Path]:
        """
        Génère les fiches régionales (Gulf, Maghreb, Mashreq, Levant).
        
        Args:
            df: DataFrame du corpus filtré
            language: Langue cible
        
        Returns:
            Liste des chemins PDF générés
        """
        from .regional_profiles import RegionalProfilesGenerator
        
        if df.empty:
            logger.warning("⚠️ DataFrame vide — Fiches régionales non générées")
            return []
        
        start_time = time.time()
        
        try:
            gen = RegionalProfilesGenerator(
                config=self.config,
                output_dir=Path(self.config.get("outputs", {}).get(
                    "regional_dir", "outputs/agent3/regional")),
                translator=None
            )
            
            paths = gen.generate_all(df, language=language)
            
            elapsed = time.time() - start_time
            logger.info(f"✓ {len(paths)} fiches régionales générées ({elapsed:.1f}s)")
            return paths
            
        except Exception as e:
            logger.error(f"❌ Erreur génération fiches régionales : {e}")
            return []

    def deploy_dashboard(
        self,
        filename: str = "dashboard",
    ) -> Optional[Path]:
        """
        Déploie le dashboard Streamlit dans le dossier de sortie.
        
        Args:
            filename: Nom du fichier (sans extension)
        
        Returns:
            Chemin du dashboard déployé ou None si erreur
        """
        import shutil
        
        try:
            output_dir = Path(self.config.get("outputs", {}).get(
                "dashboard_dir", "outputs/agent3/dashboard"))
            output_dir.mkdir(parents=True, exist_ok=True)
            
            src = PROJECT_ROOT / "agents" / "agent3_synthesis" / "dashboard.py"
            dst = output_dir / f"{filename}.py"
            
            shutil.copy2(src, dst)
            
            # Copier requirements.txt
            req_dst = output_dir / "requirements.txt"
            req_dst.write_text(
                "streamlit>=1.28\n"
                "plotly>=5.15\n"
                "pandas>=2.0\n"
                "psycopg2-binary>=2.9\n"
                "reportlab>=4.0\n"
                "python-pptx>=0.6\n"
                "Pillow>=9.0\n"
                "deep-translator>=1.9\n"
                "anthropic>=0.20\n"
                "arabic-reshaper>=3.0\n"
                "python-bidi>=0.4\n",
                encoding="utf-8"
            )
            
            logger.info(f"✓ Dashboard déployé : {dst}")
            return dst
            
        except Exception as e:
            logger.error(f"❌ Erreur déploiement dashboard : {e}")
            return None

    def run_full_pipeline(
        self,
        year_min: int | None = None,
        year_max: int | None = None,
        language: str = "fr",
        formats: list[str] | None = None,
        include_narrative: bool = True,
    ) -> dict[str, Any]:
        """
        Exécute le pipeline complet de génération de livrables.
        
        Args:
            year_min: Année minimum (défaut: depuis méta-données)
            year_max: Année maximum (défaut: depuis méta-données)
            language: Langue cible (fr, en, ar)
            formats: Liste des formats à générer
                     ["pdf", "pptx", "summary", "regional", "dashboard", "all"]
            include_narrative: Inclure analyse narrative Claude
        
        Returns:
            Dict avec tous les chemins de fichiers générés
        """
        start_time = time.time()
        logger.info(f"=== PIPELINE AGENT 3 — {language.upper()} ===")
        
        if formats is None or "all" in formats:
            formats = ["pdf", "pptx", "summary", "regional", "dashboard"]
        
        # Charger méta-données
        meta = load_metadata()
        if not meta:
            logger.error("❌ Méta-données non disponibles — pipeline aborté")
            return {"error": "Metadata unavailable", "files": {}}
        
        # Définir période
        if year_min is None:
            year_min = int(meta.get("year_min", 2016))
        if year_max is None:
            year_max = int(meta.get("year_max", 2026))
        
        logger.info(f"Période : {year_min}–{year_max}")
        logger.info(f"Total corpus : {meta.get('total', 0):,} articles")
        
        # Charger données
        df = load_data_from_db(
            year_min=year_min,
            year_max=year_max,
            pillars=("all",),
            regions=("all",),
            topics=("all",),
            corpus_type="all",
        )
        
        if df.empty:
            logger.error("❌ Aucune donnée chargée — pipeline aborté")
            return {"error": "No data loaded", "files": {}}
        
        # Générer livrables
        generated = {"pdf": [], "pptx": [], "summary": [], "regional": [], "dashboard": None}
        
        if "pdf" in formats:
            path = self.generate_pdf(
                df=df,
                language=language,
                level="technical",
                include_narrative=include_narrative,
            )
            if path:
                generated["pdf"].append(path)
        
        if "pptx" in formats:
            path = self.generate_pptx(
                df=df,
                language=language,
            )
            if path:
                generated["pptx"].append(path)
        
        if "summary" in formats:
            path = self.generate_executive_summary(
                df=df,
                language=language,
                include_narrative=include_narrative,
            )
            if path:
                generated["summary"].append(path)
        
        if "regional" in formats:
            paths = self.generate_regional_profiles(
                df=df,
                language=language,
            )
            generated["regional"].extend(paths)
        
        if "dashboard" in formats:
            path = self.deploy_dashboard()
            if path:
                generated["dashboard"] = path
        
        # Résumé
        elapsed = time.time() - start_time
        total_files = sum(
            len(v) if isinstance(v, list) else (1 if v else 0)
            for v in generated.values()
        )
        
        logger.info(f"=== PIPELINE TERMINÉ — {total_files} fichier(s) en {elapsed:.1f}s ===")
        
        return {
            "success": True,
            "elapsed_seconds": elapsed,
            "language": language,
            "period": f"{year_min}–{year_max}",
            "articles_processed": len(df),
            "files": generated,
        }

    def run_module(
        self,
        module: str,
        df: pd.DataFrame | None = None,
        language: str = "fr",
        **kwargs
    ) -> Any:
        """
        Exécute un module spécifique (PDF, PPTX, summary, etc.).
        
        Args:
            module: Nom du module ("pdf", "pptx", "summary", "regional", "dashboard")
            df: DataFrame optionnel (sinon chargé depuis DB)
            language: Langue cible
            **kwargs: Arguments spécifiques au module
        
        Returns:
            Résultat du module (chemin ou liste de chemins)
        """
        if df is None or df.empty:
            meta = load_metadata()
            if meta:
                df = load_data_from_db(
                    year_min=int(meta.get("year_min", 2016)),
                    year_max=int(meta.get("year_max", 2026)),
                )
        
        module_map = {
            "pdf": lambda: self.generate_pdf(df, language, **kwargs),
            "pptx": lambda: self.generate_pptx(df, language, **kwargs),
            "summary": lambda: self.generate_executive_summary(df, language, **kwargs),
            "regional": lambda: self.generate_regional_profiles(df, language),
            "dashboard": lambda: self.deploy_dashboard(**kwargs),
        }
        
        if module not in module_map:
            logger.error(f"❌ Module inconnu : {module}")
            return None
        
        logger.info(f"→ Exécution module : {module}")
        return module_map[module]()


# ══════════════════════════════════════════════════════════════════════════════
# CLI — Lancement depuis terminal
# ══════════════════════════════════════════════════════════════════════════════
if __name__ == "__main__":
    import argparse
    from agents.agent3_synthesis.config_loader import load_agent3_config

    parser = argparse.ArgumentParser(description="Agent 3 — ScienceHub ALECSO")
    parser.add_argument("--language", "-l", default="fr", choices=["fr", "en", "ar"])
    parser.add_argument("--formats", "-f", nargs="+", default=["all"])
    parser.add_argument("--year-min", type=int, default=None)
    parser.add_argument("--year-max", type=int, default=None)
    parser.add_argument("--no-narrative", action="store_true")
    
    args = parser.parse_args()
    
    # Configuration
    config = load_agent3_config()
    parser = argparse.ArgumentParser(...)
    
    # Exécuter pipeline
    engine = SynthesisEngine(config)
    result = engine.run_full_pipeline(
        year_min=args.year_min,
        year_max=args.year_max,
        language=args.language,
        formats=args.formats,
        include_narrative=not args.no_narrative,
    )
    
    # Afficher résumé
    print("\n" + "=" * 60)
    print("RÉSULTAT PIPELINE AGENT 3")
    print("=" * 60)
    print(f"Statut : {'✅ Succès' if result.get('success') else '❌ Échec'}")
    print(f"Durée : {result.get('elapsed_seconds', 0):.1f}s")
    print(f"Langue : {result.get('language', 'N/A')}")
    print(f"Période : {result.get('period', 'N/A')}")
    print(f"Articles : {result.get('articles_processed', 0):,}")
    print(f"\nFichiers générés :")
    for fmt, paths in result.get("files", {}).items():
        if paths:
            if isinstance(paths, list):
                print(f"  {fmt}: {len(paths)} fichier(s)")
            else:
                print(f"  {fmt}: {paths}")
    print("=" * 60 + "\n")

