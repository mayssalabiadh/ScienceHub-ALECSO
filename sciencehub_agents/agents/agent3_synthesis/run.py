"""
run.py — CLI Agent 3 v5.0
ScienceHub ALECSO — Système Multi-Agents

Usage :
    # Pipeline complet (PDF + PPTX + Summary + Regional + Dashboard)
    python -m agents.agent3_synthesis.run --all
    
    # Formats individuels
    python -m agents.agent3_synthesis.run --format pdf
    python -m agents.agent3_synthesis.run --format pptx
    python -m agents.agent3_synthesis.run --format summary
    python -m agents.agent3_synthesis.run --format regional
    python -m agents.agent3_synthesis.run --format dashboard
    
    # Avec options
    python -m agents.agent3_synthesis.run --all --lang en --no-narrative
    python -m agents.agent3_synthesis.run --format summary --lang ar
    
    # Lancer le dashboard directement
    streamlit run agents/agent3_synthesis/dashboard.py

Dépendances :
    pip install streamlit plotly pandas psycopg2-binary reportlab python-pptx
    pip install Pillow deep-translator anthropic arabic-reshaper python-bidi
"""
import argparse
import logging
import sys
from pathlib import Path
from typing import Optional

# ─── Logging configuration ─────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(message)s",
    datefmt="%H:%M:%S",
    handlers=[logging.StreamHandler(sys.stderr)]
)
logger = logging.getLogger(__name__)

# ─── Path setup ────────────────────────────────────────────────────────
ROOT_DIR = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT_DIR))


# ─── Configuration par défaut (fallback si config file manquant) ───────
DEFAULT_CONFIG = {
    "inputs": {
        "stats_dir": str(ROOT_DIR / "outputs" / "agent2" / "stats"),
        "figures_dir": str(ROOT_DIR / "outputs" / "agent2" / "figures"),
    },
    "outputs": {
        "pdf_dir": str(ROOT_DIR / "outputs" / "agent3" / "pdf"),
        "pptx_dir": str(ROOT_DIR / "outputs" / "agent3" / "pptx"),
        "summaries_dir": str(ROOT_DIR / "outputs" / "agent3" / "summaries"),
        "regional_dir": str(ROOT_DIR / "outputs" / "agent3" / "regional"),
        "dashboard_dir": str(ROOT_DIR / "outputs" / "agent3" / "dashboard"),
    },
    "generation": {
        "organization": "ALECSO",
        "report_title": "Analyse du Corpus Scientifique Arabophone",
    },
}


def load_config(config_path: str) -> dict:
    """
    Charge la configuration depuis un fichier YAML ou retourne la config par défaut.
    
    Args:
        config_path: Chemin vers le fichier de configuration YAML
    
    Returns:
        Dict de configuration
    """
    import json
    
    config_file = Path(config_path)
    
    # Essai 1 : YAML
    if config_file.exists():
        try:
            import yaml
            with open(config_file, "r", encoding="utf-8") as f:
                config = yaml.safe_load(f)
                logger.info(f"✓ Configuration chargée : {config_file}")
                return _merge_config(DEFAULT_CONFIG, config)
        except ImportError:
            logger.warning("⚠️ PyYAML non installé — fallback config par défaut")
        except Exception as e:
            logger.warning(f"⚠️ Erreur lecture config : {e}")
    
    # Essai 2 : JSON
    json_file = config_file.with_suffix(".json")
    if json_file.exists():
        try:
            with open(json_file, "r", encoding="utf-8") as f:
                config = json.load(f)
                logger.info(f"✓ Configuration chargée : {json_file}")
                return _merge_config(DEFAULT_CONFIG, config)
        except Exception as e:
            logger.warning(f"⚠️ Erreur lecture config JSON : {e}")
    
    # Fallback : config par défaut
    logger.info("ℹ️ Utilisation de la configuration par défaut")
    return DEFAULT_CONFIG


def _merge_config(default: dict, override: dict) -> dict:
    """Fusionne deux dicts de configuration (override prioritaires)."""
    result = default.copy()
    for key, value in override.items():
        if isinstance(value, dict) and key in result and isinstance(result[key], dict):
            result[key] = _merge_config(result[key], value)
        else:
            result[key] = value
    return result


# ─── Argument parsing ──────────────────────────────────────────────────
def parse_args():
    parser = argparse.ArgumentParser(
        description="Agent 3 — Synthèse et génération de rapports ScienceHub ALECSO",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=""
    )
    
    # Groupe mutuellement exclusif : --all OU --format
    grp = parser.add_mutually_exclusive_group(required=True)
    grp.add_argument(
        "--all",
        action="store_true",
        help="Générer tous les livrables (PDF + PPTX + Summary + Regional + Dashboard)"
    )
    grp.add_argument(
        "--format",
        choices=["pdf", "pptx", "summary", "regional", "dashboard"],
        help="Générer un format spécifique"
    )
    
    # Options supplémentaires
    parser.add_argument(
        "--lang",
        choices=["fr", "en", "ar"],
        default="fr",
        help="Langue des documents générés (défaut: fr)"
    )
    parser.add_argument(
        "--level",
        choices=["technical", "executive"],
        default="technical",
        help="Niveau de détail du rapport (défaut: technical)"
    )
    parser.add_argument(
        "--no-narrative",
        action="store_true",
        help="Désactiver l'analyse narrative Claude API (plus rapide)"
    )
    parser.add_argument(
        "--config",
        type=str,
        default="config/agent3.yaml",
        help="Chemin vers le fichier de configuration YAML (défaut: config/agent3.yaml)"
    )
    parser.add_argument(
        "--year-min",
        type=int,
        default=None,
        help="Année minimum du corpus (défaut: depuis BD)"
    )
    parser.add_argument(
        "--year-max",
        type=int,
        default=None,
        help="Année maximum du corpus (défaut: depuis BD)"
    )
    
    return parser.parse_args()


# ─── Main execution ────────────────────────────────────────────────────
def main():
    args = parse_args()
    
    # Charger configuration
    config = load_config(args.config)
    
    # Header
    logger.info("=" * 70)
    logger.info("🔬 SCIENCEHUB ALECSO — AGENT 3 : SYNTHÈSE ET GÉNÉRATION")
    logger.info("=" * 70)
    logger.info(f"  Langue : {args.lang.upper()}")
    logger.info(f"  Niveau : {args.level}")
    logger.info(f"  Narrative IA : {'❌ Désactivée' if args.no_narrative else '✅ Activée'}")
    logger.info(f"  Période : {args.year_min or 'auto'} – {args.year_max or 'auto'}")
    logger.info("=" * 70)
    
    # Initialiser le moteur de synthèse
    try:
        from agents.agent3_synthesis.synthesis_engine import SynthesisEngine
        engine = SynthesisEngine(config)
    except ImportError as e:
        logger.error(f"❌ Erreur import SynthesisEngine : {e}")
        logger.error("→ Vérifiez que le package est installé : pip install -e .")
        sys.exit(1)
    except Exception as e:
        logger.error(f"❌ Erreur initialisation SynthesisEngine : {e}")
        sys.exit(1)
    
    # Déterminer les formats à générer
    if args.all:
        formats = ["pdf", "pptx", "summary", "regional", "dashboard"]
        logger.info("📦 Pipeline complet : tous les formats")
    else:
        formats = [args.format]
        logger.info(f"📄 Format unique : {args.format}")
    
    logger.info("=" * 70)
    logger.info("🚀 EXÉCUTION DU PIPELINE...")
    logger.info("=" * 70)
    
    # Exécuter le pipeline
    try:
        result = engine.run_full_pipeline(
            year_min=args.year_min,
            year_max=args.year_max,
            language=args.lang,
            formats=formats,
            include_narrative=not args.no_narrative,
        )
    except Exception as e:
        logger.error(f"❌ Erreur exécution pipeline : {e}")
        logger.exception("Stack trace complète :")
        sys.exit(1)
    
    # Afficher résultats
    logger.info("")
    logger.info("=" * 70)
    logger.info("📊 RÉSULTATS")
    logger.info("=" * 70)
    
    if result.get("success"):
        logger.info(f"  ✅ Statut : SUCCÈS")
        logger.info(f"  ⏱️  Durée : {result.get('elapsed_seconds', 0):.1f} secondes")
        logger.info(f"  📅 Période : {result.get('period', 'N/A')}")
        logger.info(f"  📄 Articles traités : {result.get('articles_processed', 0):,}")
        logger.info("")
        logger.info("  📁 Fichiers générés :")
        
        files = result.get("files", {})
        for fmt, paths in files.items():
            if paths:
                if isinstance(paths, list):
                    for p in paths:
                        logger.info(f"     [{fmt:10}] {p}")
                else:
                    logger.info(f"     [{fmt:10}] {paths}")
        
        logger.info("")
        logger.info("=" * 70)
        logger.info("✅ PIPELINE TERMINÉ AVEC SUCCÈS")
        logger.info("=" * 70)
        
        # Instructions pour le dashboard
        if "dashboard" in files and files["dashboard"]:
            logger.info("")
            logger.info("🖥️  POUR LANCER LE DASHBOARD :")
            logger.info(f"   streamlit run {files['dashboard']}")
            logger.info("   → http://localhost:8501")
            logger.info("")
        
    else:
        logger.error(f"  ❌ Statut : ÉCHEC")
        logger.error(f"  💬 Erreur : {result.get('error', 'Inconnue')}")
        logger.info("=" * 70)
        sys.exit(1)


if __name__ == "__main__":
    main()