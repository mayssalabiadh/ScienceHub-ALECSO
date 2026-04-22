"""
collect_monthly.py — Collecte incrémentale mensuelle ScienceHub ALECSO
=======================================================================
Lance la collecte des nouveaux articles depuis le mois précédent,
puis déclenche le pipeline analytique Agent 5 (Agent1 → Agent2 → Agent3).

Usage :
    python collect_monthly.py                    # collecte mois précédent
    python collect_monthly.py --from 2026-03-01  # collecte depuis date précise
    python collect_monthly.py --dry-run          # simulation sans écriture DB
    python collect_monthly.py --skip-pipeline    # collecte uniquement, sans Agent5

Planification (cron Linux) — configurable dans cron.yaml :
    0 2 1 * * cd /app && python collect_monthly.py >> logs/cron.log 2>&1
"""

import os
import sys
import json
import argparse
import logging
import logging.config
import yaml
from datetime import datetime, date
from pathlib import Path

# ── Logging ────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger(__name__)

# ── Racine du projet collecte ───────────────────────────────────────────
COLLECTE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(COLLECTE_DIR))

# ── Racine du projet agents ─────────────────────────────────────────────
AGENTS_DIR = COLLECTE_DIR.parent / "sciencehub_agents"
sys.path.insert(0, str(AGENTS_DIR))


# ================================================================== #
#  Chargement configuration                                            #
# ================================================================== #
def load_cron_config(path: str = "cron.yaml") -> dict:
    """Charge la config depuis cron.yaml (chemins, max_results, schedule)."""
    candidates = [
        path,
        COLLECTE_DIR / path,
        COLLECTE_DIR / "cron.yaml",
    ]
    for p in candidates:
        if Path(p).exists():
            with open(p, "r", encoding="utf-8") as f:
                cfg = yaml.safe_load(f)
                logger.info(f"Config chargée : {p}")
                return cfg
    logger.warning("cron.yaml introuvable → valeurs par défaut")
    return {}


# ================================================================== #
#  Calcul de la date de collecte                                       #
# ================================================================== #
def get_from_date(override: str = None) -> str:
    """
    Retourne la date de début de collecte.
    - Si --from fourni → utilise cette date
    - Sinon → 1er du mois précédent
    """
    if override:
        return override

    today = date.today()
    if today.month == 1:
        first_of_prev = date(today.year - 1, 12, 1)
    else:
        first_of_prev = date(today.year, today.month - 1, 1)

    return first_of_prev.strftime("%Y-%m-%d")


# ================================================================== #
#  Collecte incrémentale                                               #
# ================================================================== #
def run_collection(from_date: str, cfg: dict, dry_run: bool = False) -> dict:
    """
    Lance la collecte depuis from_date via les mêmes collectors que bootstrap.py.
    Retourne un rapport {source: {saved, duration}}.
    """
    from config import LOGGING_CONFIG
    from database_postgresql import Database
    from collectors import (
        OpenAlexCollector, ArxivCollector, EricCollector,
        SemanticScholarCollector, ZenodoCollector, ACLCollector,
    )

    logging.config.dictConfig(LOGGING_CONFIG)

    col_cfg = cfg.get("collectors", {})

    # Limites mensuelles (beaucoup plus petites que le bootstrap initial)
    limits = {
        "openalex_sciences":      col_cfg.get("openalex_sciences",      200),
        "arxiv":                  col_cfg.get("arxiv",                  200),
        "acl_sciences":           col_cfg.get("acl_sciences",            50),
        "semantic_scholar":       col_cfg.get("semantic_scholar",        100),
        "eric":                   col_cfg.get("eric",                   200),
        "openalex_education":     col_cfg.get("openalex_education",     200),
        "acl_education":          col_cfg.get("acl_education",           50),
        "openalex_culture":       col_cfg.get("openalex_culture",        200),
        "zenodo":                 col_cfg.get("zenodo",                  100),
    }

    logger.info("=" * 65)
    logger.info(f"COLLECTE MENSUELLE — depuis {from_date}")
    logger.info(f"Mode : {'DRY-RUN (simulation)' if dry_run else 'PRODUCTION'}")
    logger.info("=" * 65)

    if dry_run:
        logger.info("[DRY-RUN] Aucune écriture en base — simulation uniquement")
        return {"dry_run": True, "from_date": from_date}

    db = Database()

    collectors_config = [
        # Sciences
        (OpenAlexCollector("sciences", db),        from_date, limits["openalex_sciences"]),
        (ArxivCollector(db),                        from_date, limits["arxiv"]),
        (ACLCollector("sciences", db),              from_date, limits["acl_sciences"]),
        (SemanticScholarCollector("sciences", db),  from_date, limits["semantic_scholar"]),
        # Education
        (EricCollector(db),                         from_date, limits["eric"]),
        (OpenAlexCollector("education", db),        from_date, limits["openalex_education"]),
        (ACLCollector("education", db),             from_date, limits["acl_education"]),
        # Culture
        (OpenAlexCollector("culture", db),          from_date, limits["openalex_culture"]),
        (ZenodoCollector(db),                       from_date, limits["zenodo"]),
    ]

    rapport = {}
    total_saved = 0

    for collector, fd, max_results in collectors_config:
        name = f"{collector.source_name}_{collector.pillar}"
        logger.info(f"→ {name} (max {max_results} articles depuis {fd})")
        try:
            result = collector.run_collection(from_date=fd, max_results=max_results)
            rapport[name]  = result
            total_saved   += result.get("saved", 0)
            logger.info(f"  {result.get('saved', 0)} nouveaux articles ({result.get('duration', 0):.1f}s)")
        except Exception as e:
            logger.error(f"  Collecte {name} échouée : {e}")
            rapport[name] = {"error": str(e), "saved": 0}

    logger.info("=" * 65)
    logger.info(f"COLLECTE TERMINÉE — {total_saved} nouveaux articles au total")
    logger.info("=" * 65)

    rapport["_total_saved"] = total_saved
    rapport["_from_date"]   = from_date
    rapport["_timestamp"]   = datetime.now().isoformat()
    return rapport


# ================================================================== #
#  Téléchargement PDFs (optionnel)                                    #
# ================================================================== #
def run_pdf_download(cfg: dict):
    """Télécharge les PDFs (arXiv + ACL uniquement)."""
    if not cfg.get("download_pdfs", True):
        logger.info("Téléchargement PDFs désactivé")
        return
    
    try:
        import download_pdfs
        logger.info("→ Téléchargement PDFs (arXiv + ACL)...")
    
        pdf_limit = cfg.get("pdf_monthly_limit", 100)
        download_pdfs.main(limit=pdf_limit, source_filter=None)  # None = arXiv + ACL
        
        logger.info("✓ Téléchargement PDFs terminé")
    except AttributeError:
        # Fallback si main() n'existe pas encore
        logger.warning("download_pdfs.main() non trouvé → utilisation subprocess")
        import subprocess
        subprocess.run([sys.executable, str(COLLECTE_DIR / "download_pdfs.py")], 
                      cwd=str(COLLECTE_DIR), check=True)
    except Exception as e:
        logger.warning(f"Téléchargement PDFs échoué (non bloquant) : {e}")


# ================================================================== #
#  Nettoyage et enrichissement                                         #
# ================================================================== #
def run_cleaning(cfg: dict):
    """Lance clean_and_verify.py si activé."""
    if not cfg.get("run_cleaning", True):
        return
    try:
        import subprocess
        logger.info("→ Nettoyage et vérification...")
        subprocess.run(
            [sys.executable, str(COLLECTE_DIR / "clean_and_verify.py")],
            cwd=str(COLLECTE_DIR),
            check=True,
            env={**os.environ, "PYTHONUTF8": "1"},
        )
    except Exception as e:
        logger.warning(f"Nettoyage échoué (non bloquant) : {e}")


def run_enrichment(cfg: dict):
    """Lance enrich_data.py si activé."""
    if not cfg.get("run_enrichment", True):
        return
    try:
        import subprocess
        logger.info("→ Enrichissement des données...")
        subprocess.run(
            [sys.executable, str(COLLECTE_DIR / "enrich_data.py")],
            cwd=str(COLLECTE_DIR),
            check=True,
            env={**os.environ, "PYTHONUTF8": "1"},
        )
    except Exception as e:
        logger.warning(f"Enrichissement échoué (non bloquant) : {e}")

# ================================================================== #
#  Correction qualité                                                  #
# ================================================================== #
def run_fix_quality(cfg: dict):
    """Lance fix_quality.py si activé."""
    if not cfg.get("run_fix_quality", True):
        logger.info("Correction qualité désactivée dans cron.yaml")
        return
    try:
        import subprocess
        logger.info("→ Correction de la qualité des données...")
        subprocess.run(
            [sys.executable, str(COLLECTE_DIR / "fix_quality.py")],
            cwd=str(COLLECTE_DIR),
            check=True,
            env={**os.environ, "PYTHONUTF8": "1"},
        )
        logger.info("✓ Correction qualité terminée")
    except subprocess.CalledProcessError as e:
        logger.error(f"Correction qualité échouée (code {e.returncode})")
    except Exception as e:
        logger.warning(f"Correction qualité échouée (non bloquant) : {e}")


# ================================================================== #
#  Recalcul des scores                                                 #
# ================================================================== #
def run_recalculate_scores(cfg: dict):
    """Lance recalculate_score.py si activé."""
    if not cfg.get("run_recalculate_scores", True):
        logger.info("Recalcul des scores désactivé dans cron.yaml")
        return
    try:
        import subprocess
        logger.info("→ Recalcul des scores de qualité...")
        subprocess.run(
            [sys.executable, str(COLLECTE_DIR / "recalculate_score.py")],
            cwd=str(COLLECTE_DIR),
            check=True,
            env={**os.environ, "PYTHONUTF8": "1"},
        )
        logger.info("✓ Recalcul des scores terminé")
    except subprocess.CalledProcessError as e:
        logger.error(f"Recalcul des scores échoué (code {e.returncode})")
    except Exception as e:
        logger.warning(f"Recalcul des scores échoué (non bloquant) : {e}")

# ================================================================== #
#  Pipeline analytique Agent 5                                         #
# ================================================================== #
def run_agent5_pipeline(cfg: dict) -> dict:
    """Déclenche Agent 5 --force après la collecte."""
    import subprocess
    logger.info("=" * 65)
    logger.info("PIPELINE ANALYTIQUE — Agent 5 (--force)")
    logger.info("=" * 65)

    agent5_cmd = cfg.get("agent5_command", [
        sys.executable, "-m", "agents.agent5_orchestrator.run", "--force"
    ])

    try:
        proc = subprocess.run(
            agent5_cmd,
            cwd=str(AGENTS_DIR),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env={**os.environ, "PYTHONUTF8": "1"},
        )
        if proc.returncode == 0:
            logger.info("Agent 5 → SUCCÈS")
        else:
            logger.error(f"Agent 5 → ÉCHEC (code {proc.returncode})")
            if proc.stderr:
                logger.error(proc.stderr[-500:])
        return {"returncode": proc.returncode}
    except Exception as e:
        logger.error(f"Agent 5 exception : {e}")
        return {"error": str(e)}


# ================================================================== #
#  Sauvegarde du rapport de collecte                                   #
# ================================================================== #
def save_rapport(rapport: dict, cfg: dict):
    """Sauvegarde le rapport JSON dans logs/."""
    log_dir = Path(cfg.get("log_dir", str(COLLECTE_DIR / "logs")))
    log_dir.mkdir(parents=True, exist_ok=True)
    ts   = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = log_dir / f"collect_{ts}.json"
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(rapport, f, ensure_ascii=False, indent=2, default=str)
        logger.info(f"Rapport sauvegardé : {path}")
    except Exception as e:
        logger.warning(f"Sauvegarde rapport échouée : {e}")


# ================================================================== #
#  Point d'entrée                                                      #
# ================================================================== #
def parse_args():
    p = argparse.ArgumentParser(
        description="Collecte mensuelle incrémentale ScienceHub ALECSO"
    )
    p.add_argument(
        "--from", dest="from_date", default=None,
        help="Date de début collecte (YYYY-MM-DD). Défaut : 1er du mois précédent."
    )
    p.add_argument(
        "--dry-run", action="store_true",
        help="Simulation sans écriture en base ni lancement Agent 5."
    )
    p.add_argument(
        "--skip-pipeline", action="store_true",
        help="Collecte uniquement — ne pas lancer Agent 5 ensuite."
    )
    p.add_argument(
        "--config", default="cron.yaml",
        help="Chemin vers cron.yaml (défaut : cron.yaml)"
    )
    return p.parse_args()


def main():
    args   = parse_args()
    cfg    = load_cron_config(args.config)

    from_date = get_from_date(args.from_date)
    logger.info(f"Collecte depuis : {from_date}")

    # 1. Collecte
    rapport = run_collection(from_date, cfg, dry_run=args.dry_run)

    if args.dry_run:
        logger.info("DRY-RUN terminé — aucune modification effectuée")
        return

    # 2. PDFs
    run_pdf_download(cfg)

    # 3. Nettoyage
    run_cleaning(cfg)

    # 4. Enrichissement
    run_enrichment(cfg)

    # 5. Correction qualité 
    run_fix_quality(cfg)

    # 6. Recalcul des scores 
    run_recalculate_scores(cfg)

    # 7. Pipeline analytique
    if not args.skip_pipeline:
        agent5_result = run_agent5_pipeline(cfg)
        rapport["agent5"] = agent5_result
    else:
        logger.info("Pipeline Agent 5 ignoré (--skip-pipeline)")

    # 8. Rapport
    save_rapport(rapport, cfg)

    total = rapport.get("_total_saved", 0)
    logger.info("=" * 65)
    logger.info(f"CYCLE MENSUEL TERMINÉ — {total} nouveaux articles traités")
    logger.info("=" * 65)


if __name__ == "__main__":
    main()