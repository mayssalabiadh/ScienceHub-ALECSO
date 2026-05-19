"""
collect_monthly.py — Collecte incrémentale mensuelle ScienceHub ALECSO
=======================================================================
Usage :
    python collect_monthly.py                    # collecte mois précédent
    python collect_monthly.py --from 2026-03-01  # collecte depuis date précise
    python collect_monthly.py --dry-run          # simulation sans écriture DB
    python collect_monthly.py --skip-pipeline    # collecte uniquement, sans pipeline
    python collect_monthly.py --skip-agents      # collecte + pipeline, sans agents IA

Planification (cron Linux) :
    0 2 1 * * cd /app && python collect_monthly.py >> logs/cron.log 2>&1
"""

import os
import subprocess
import sys
import json
import argparse
import logging
import logging.config
import yaml
from datetime import datetime, date
from pathlib import Path

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger(__name__)

# ── Gestion des chemins PYTHONPATH ─────────────────────────────────────
CRONJOB_DIR  = Path(__file__).resolve().parent
PROJECT_ROOT = CRONJOB_DIR.parent           # sciencehub_collecte/
AGENTS_DIR   = PROJECT_ROOT.parent / "sciencehub_agents"

# Ajouter la RACINE du projet pour trouver database/
PROJECT_PARENT = PROJECT_ROOT.parent        # ScienceHub-ALECSO/
if str(PROJECT_PARENT) not in sys.path:
    sys.path.insert(0, str(PROJECT_PARENT))
    logger.debug(f"📁 PYTHONPATH étendu : {PROJECT_PARENT}")

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

if AGENTS_DIR.exists() and str(AGENTS_DIR) not in sys.path:
    sys.path.insert(0, str(AGENTS_DIR))

logger.debug(f"📁 PROJECT_ROOT: {PROJECT_ROOT}")
logger.debug(f"📁 PROJECT_PARENT: {PROJECT_PARENT}")
logger.debug(f"📁 PYTHONPATH: {[p for p in sys.path if 'ScienceHub' in p]}")


# ================================================================== #
#  Config                                                              #
# ================================================================== #

def load_cron_config(path: str = "cron.yaml") -> dict:
    candidates = [path, CRONJOB_DIR / path, PROJECT_ROOT / "cronjob" / path]
    for p in candidates:
        p_path = Path(p)
        if p_path.exists():
            with open(p_path, "r", encoding="utf-8") as f:
                cfg = yaml.safe_load(f)
                logger.info(f"✅ Config chargée : {p_path}")
                return cfg
    logger.warning("⚠️ cron.yaml introuvable → valeurs par défaut")
    return {}


# ================================================================== #
#  Date de collecte                                                    #
# ================================================================== #

def get_from_date(override: str = None) -> str:
    if override:
        return override
    today = date.today()
    if today.month == 1:
        first_of_prev = date(today.year - 1, 12, 1)
    else:
        first_of_prev = date(today.year, today.month - 1, 1)
    return first_of_prev.strftime("%Y-%m-%d")


# ================================================================== #
#  Collecte principale                                               #
# ================================================================== #

def run_collection(from_date: str, cfg: dict, dry_run: bool = False) -> dict:
    from config.config_pipeline import LOGGING_CONFIG
    from pipeline.database_postgresql import Database
    from collectors import (
        OpenAlexCollector, ArxivCollector, EricCollector,
        SemanticScholarCollector, ZenodoCollector, ACLCollector,
    )

    logging.config.dictConfig(LOGGING_CONFIG)

    col_cfg = cfg.get("collectors", {})
    limits = {
        "openalex_sciences":  col_cfg.get("openalex_sciences",  200),
        "arxiv":              col_cfg.get("arxiv",              200),
        "acl_sciences":       col_cfg.get("acl_sciences",        50),
        "semantic_scholar":   col_cfg.get("semantic_scholar",   100),
        "eric":               col_cfg.get("eric",               200),
        "openalex_education": col_cfg.get("openalex_education", 200),
        "acl_education":      col_cfg.get("acl_education",       50),
        "openalex_culture":   col_cfg.get("openalex_culture",   200),
        "zenodo":             col_cfg.get("zenodo",             100),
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
        (OpenAlexCollector("sciences", db),        from_date, limits["openalex_sciences"],  "openalex_sciences"),
        (ArxivCollector(db),                       from_date, limits["arxiv"],              "arxiv"),
        (ACLCollector("sciences", db),             from_date, limits["acl_sciences"],       "acl_sciences"),
        (SemanticScholarCollector("sciences", db), from_date, limits["semantic_scholar"],   "semantic_scholar"),
        (EricCollector(db),                        from_date, limits["eric"],               "eric"),
        (OpenAlexCollector("education", db),       from_date, limits["openalex_education"], "openalex_education"),
        (ACLCollector("education", db),            from_date, limits["acl_education"],      "acl_education"),
        (OpenAlexCollector("culture", db),         from_date, limits["openalex_culture"],   "openalex_culture"),
        (ZenodoCollector(db),                      from_date, limits["zenodo"],             "zenodo"),
    ]

    rapport     = {}
    total_saved = 0
    fresh_ids   = []

    for collector, fd, max_results, name in collectors_config:
        logger.info(f"→ {name} (max {max_results} articles depuis {fd})")
        try:
            result = collector.run_collection(from_date=fd, max_results=max_results)
            rapport[name] = {
                "collected":  result["collected"],
                "saved":      result["saved"],
                "duplicates": result["duplicates"],
                "duration":   result["duration"],
                "status":     result["status"],
                "from_date":  fd,
                "max_limit":  max_results,
            }
            total_saved += result["saved"]

            new_ids = result.get("saved_ids", [])
            fresh_ids.extend(new_ids)

            logger.info(
                f"  ✓ {result['collected']} collectés, "
                f"{result['saved']} nouveaux, "
                f"{result['duplicates']} doublons ({result['duration']}s)"
            )
        except Exception as e:
            logger.error(f"  ✗ Collecte {name} échouée : {type(e).__name__}: {e}", exc_info=True)
            rapport[name] = {
                "error": f"{type(e).__name__}: {e}",
                "collected": 0, "saved": 0, "duration": 0, "status": "error",
            }

    logger.info("=" * 65)
    logger.info(f"COLLECTE TERMINÉE — {total_saved} nouveaux articles au total")
    logger.info("=" * 65)

    rapport["_total_saved"] = total_saved
    rapport["_fresh_ids"]   = fresh_ids
    rapport["_fresh_count"] = len(fresh_ids)
    rapport["_from_date"]   = from_date
    rapport["_timestamp"]   = datetime.now().isoformat()
    rapport["_mode"]        = "production"

    return rapport


# ================================================================== #
#  Lancement Agent1 + Agent2 sur IDs frais — NOUVEAU                  #
# ================================================================== #

def _run_agent_subprocess(module: str, extra_args: list, label: str, timeout: int) -> dict:
    """Lance un agent via subprocess dans AGENTS_DIR."""
    if not AGENTS_DIR.exists():
        logger.error(f"✗ AGENTS_DIR introuvable : {AGENTS_DIR}")
        return {"status": "error", "error": f"AGENTS_DIR manquant : {AGENTS_DIR}"}

    cmd   = [sys.executable, "-m", module] + extra_args
    start = datetime.now()

    logger.info(f"→ {label}")
    logger.debug(f"   cmd : {' '.join(cmd)}")
    logger.debug(f"   cwd : {AGENTS_DIR}")

    try:
        env = {**os.environ, "PYTHONUTF8": "1"}
        pythonpath_parts = [str(AGENTS_DIR)]
        if "PYTHONPATH" in os.environ:
            pythonpath_parts.append(os.environ["PYTHONPATH"])
        env["PYTHONPATH"] = os.pathsep.join(pythonpath_parts)
        
        result   = subprocess.run(
            cmd,
            cwd=str(AGENTS_DIR),
            capture_output=False,
            timeout=timeout,
            env=env,
        )
        duration = round((datetime.now() - start).total_seconds(), 1)

        if result.returncode == 0:
            logger.info(f"  ✓ {label} terminé ({duration}s)")
            return {"status": "success", "duration": duration}
        else:
            logger.error(f"  ✗ {label} — code retour {result.returncode} ({duration}s)")
            return {"status": "failed",  "duration": duration, "returncode": result.returncode}

    except subprocess.TimeoutExpired:
        logger.error(f"  ✗ {label} — timeout après {timeout}s")
        return {"status": "timeout", "timeout_s": timeout}
    except Exception as e:
        logger.error(f"  ✗ {label} — {type(e).__name__}: {e}")
        return {"status": "error", "error": str(e)}


def run_agents(fresh_ids: list[int], cfg: dict) -> dict:
    """
    Lance Agent1 (extraction NLP) puis Agent2 (analyse statistique)
    en leur passant uniquement les IDs des articles frais.
    """
    agents_cfg = cfg.get("agents", {})
    rapport    = {}

    if not fresh_ids:
        logger.warning("⚠️  Aucun article frais — Agent1 et Agent2 ignorés")
        return {
            "agent1": {"status": "skipped", "reason": "no_fresh_articles"},
            "agent2": {"status": "skipped", "reason": "no_fresh_articles"},
        }

    logger.info("=" * 65)
    logger.info(f"AGENTS IA — {len(fresh_ids)} article(s) frais à traiter")
    logger.info("=" * 65)

    ids_file   = None
    ids_as_str = [str(i) for i in fresh_ids]

    if len(fresh_ids) > 500:
        ids_file = PROJECT_ROOT / "logs" / f"fresh_ids_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        ids_file.parent.mkdir(parents=True, exist_ok=True)
        ids_file.write_text(json.dumps(fresh_ids))
        ids_args = ["--ids-file", str(ids_file)]
        logger.info(f"   IDs → fichier temporaire : {ids_file}")
    else:
        ids_args = ["--ids"] + ids_as_str

    try:
        # ── Agent 1 ────────────────────────────────
        if agents_cfg.get("run_agent1", True):
            rapport["agent1"] = _run_agent_subprocess(
                module     = "agents.agent1_extraction.run",
                extra_args = ids_args,
                label      = f"Agent 1 — Extraction NLP ({len(fresh_ids)} articles)",
                timeout    = agents_cfg.get("agent1_timeout", 3600),
            )
        else:
            logger.info("⏭️  Agent 1 désactivé dans cron.yaml (agents.run_agent1: false)")
            rapport["agent1"] = {"status": "skipped", "reason": "disabled_in_config"}
        # ── Agent 2 ────────────────────────────────
        if agents_cfg.get("run_agent2", True):
            rapport["agent2"] = _run_agent_subprocess(
                module     = "agents.agent2_analysis.run",
                extra_args = ["--all"] + ids_args,
                label      = f"Agent 2 — Analyse ({len(fresh_ids)} articles)",
                timeout    = agents_cfg.get("agent2_timeout", 7200),
            )
        else:
            logger.info("⏭️  Agent 2 désactivé dans cron.yaml (agents.run_agent2: false)")
            rapport["agent2"] = {"status": "skipped", "reason": "disabled_in_config"}
        # ── Agent 5 — Orchestrator (vérification globale) ────────────────
        if agents_cfg.get("run_agent5", True):
            rapport["agent5"] = _run_agent_subprocess(
                module     = "agents.agent5_orchestrator.run",
                extra_args = ["--status"],
                label      = "Agent 5 — Orchestrator (status check)",
                timeout    = agents_cfg.get("agent5_timeout", 300),
            )
        else:
            logger.info("⏭️  Agent 5 désactivé dans cron.yaml (agents.run_agent5: false)")
            rapport["agent5"] = {"status": "skipped", "reason": "disabled_in_config"}
            
    finally:
        if ids_file and ids_file.exists():
            ids_file.unlink()
            logger.debug(f"🗑️  Fichier IDs temporaire supprimé")

    rapport["article_count"] = len(fresh_ids)
    return rapport


# ================================================================== #
#  Téléchargement PDFs                                                 #
# ================================================================== #

def run_pdf_download(cfg: dict):
    if not cfg.get("download_pdfs", True):
        logger.info("⏭️ Téléchargement PDFs désactivé dans cron.yaml")
        return
    try:
        from pipeline.download_pdfs import main as pdf_main
        logger.info("→ Téléchargement PDFs (arXiv + ACL)...")
        pdf_main(limit=cfg.get("pdf_monthly_limit", 100), source_filter=None)
        logger.info("✓ Téléchargement PDFs terminé")
    except Exception as e:
        logger.warning(f"⚠️ Téléchargement PDFs échoué (non bloquant) : {type(e).__name__}: {e}")


# ================================================================== #
#  Scripts pipeline — fenêtre temporelle via env                       #
# ================================================================== #

def _run_pipeline_script(script_name: str, label: str, window_hours: int):
    """Lance un script pipeline avec PYTHONPATH enrichi."""
    try:
        logger.info(f"→ {label} (fenêtre : {window_hours}h)...")
        
        # Ajouter la racine du projet au PYTHONPATH du subprocess
        env = {
            **os.environ,
            "PYTHONUTF8": "1",
            "PIPELINE_WINDOW_HOURS": str(window_hours),
        }
        
        # Construire PYTHONPATH avec la racine du projet en premier
        pythonpath_parts = [str(PROJECT_PARENT)]  # ScienceHub-ALECSO/
        if "PYTHONPATH" in os.environ:
            pythonpath_parts.append(os.environ["PYTHONPATH"])
        env["PYTHONPATH"] = os.pathsep.join(pythonpath_parts)
        
        logger.debug(f"🔧 PYTHONPATH pour subprocess: {env['PYTHONPATH']}")
        
        subprocess.run(
            [sys.executable, str(PROJECT_ROOT / "pipeline" / script_name)],
            cwd=str(PROJECT_ROOT / "pipeline"),
            capture_output=False,
            env=env,  # ← Utiliser l'environnement enrichi
        )
        logger.info(f"✓ {label} terminé")
    except Exception as e:
        logger.warning(f"⚠️ {label} échoué (non bloquant) : {type(e).__name__}: {e}")


def run_cleaning(cfg: dict, window_hours: int):
    if not cfg.get("run_cleaning", True):
        logger.info("⏭️ Nettoyage désactivé dans cron.yaml")
        return
    _run_pipeline_script("clean_and_verify.py", "Nettoyage et vérification", window_hours)


def run_enrichment(cfg: dict, window_hours: int):
    if not cfg.get("run_enrichment", True):
        logger.info("⏭️ Enrichissement désactivé dans cron.yaml")
        return
    _run_pipeline_script("enrich_data.py", "Enrichissement des données", window_hours)


def run_fix_quality(cfg: dict, window_hours: int):
    if not cfg.get("run_fix_quality", True):
        logger.info("⏭️ Correction qualité désactivé dans cron.yaml")
        return
    _run_pipeline_script("fix_quality.py", "Correction qualité", window_hours)


def run_recalculate_scores(cfg: dict, window_hours: int):
    if not cfg.get("run_recalculate_scores", True):
        logger.info("⏭️ Recalcul des scores désactivé dans cron.yaml")
        return
    _run_pipeline_script("recalculate_score.py", "Recalcul des scores", 0)


# ================================================================== #
#  Rapport JSON                                                        #
# ================================================================== #

def save_rapport(rapport: dict, cfg: dict):
    log_dir = Path(cfg.get("log_dir", str(PROJECT_ROOT / "logs")))
    log_dir.mkdir(parents=True, exist_ok=True)
    ts   = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = log_dir / f"collect_monthly_{ts}.json"
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(rapport, f, ensure_ascii=False, indent=2, default=str)
        logger.info(f"📄 Rapport sauvegardé : {path}")
        return path
    except Exception as e:
        logger.warning(f"⚠️ Sauvegarde rapport échouée : {type(e).__name__}: {e}")
        return None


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
    p.add_argument("--dry-run",       action="store_true", help="Simulation sans écriture DB.")
    p.add_argument("--skip-pipeline", action="store_true", help="Collecte uniquement, sans pipeline.")
    p.add_argument("--skip-agents",   action="store_true", help="Collecte + pipeline, sans Agent1/2.")
    p.add_argument("--config",        default="cron.yaml", help="Chemin vers cron.yaml.")
    p.add_argument("--verbose", "-v", action="store_true", help="Logs DEBUG.")
    return p.parse_args()


def main():
    args = parse_args()

    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)
        logger.debug("🔍 Mode verbeux activé")

    cfg          = load_cron_config(args.config)
    window_hours = int(cfg.get("pipeline_window_hours", 0))

    if window_hours > 0:
        logger.info(f"⏱️  Fenêtre pipeline : {window_hours}h")
    else:
        logger.info("⏱️  Fenêtre pipeline : corpus complet")

    from_date = get_from_date(args.from_date)
    logger.info(f"📅 Collecte depuis : {from_date}")

    collection_start = datetime.now()

    # ── 1. Collecte ───────────────────────────────────────────────────
    rapport = run_collection(from_date, cfg, dry_run=args.dry_run)

    if args.dry_run:
        logger.info("✅ DRY-RUN terminé — aucune modification effectuée")
        save_rapport(rapport, cfg)
        return

    if args.skip_pipeline:
        logger.info("⏭️ Pipeline désactivé (--skip-pipeline)")
        save_rapport(rapport, cfg)
        return

    # # ── 2. PDFs ───────────────────────────────────────────────────────
    # run_pdf_download(cfg)

    # # ── 3. Nettoyage ──────────────────────────────────────────────────
    # run_cleaning(cfg, window_hours)

    # # ── 4. Enrichissement ─────────────────────────────────────────────
    # run_enrichment(cfg, window_hours)

    # # ── 5. Correction qualité ─────────────────────────────────────────
    # run_fix_quality(cfg, window_hours)

    # # ── 6. Recalcul scores ────────────────────────────────────────────
    # run_recalculate_scores(cfg, window_hours)

    # ── 7. Agents IA sur les IDs frais ────────────────────────────────
    
    if not args.skip_agents:
        fresh_ids = rapport.get("_fresh_ids", [])
        logger.info(f"📋 {len(fresh_ids)} article(s) frais à transmettre aux agents")
        rapport["_agents"] = run_agents(fresh_ids, cfg)
    else:
        logger.info("⏭️ Agents IA ignorés (--skip-agents)")
        rapport["_agents"] = {"status": "skipped", "reason": "--skip-agents"}

    # ── 8. Rapport final ──────────────────────────────────────────────
    report_path = save_rapport(rapport, cfg)

    total    = rapport.get("_total_saved", 0)
    fresh_ct = rapport.get("_fresh_count", 0)
    a1       = rapport.get("_agents", {}).get("agent1", {}).get("status", "—")
    a2       = rapport.get("_agents", {}).get("agent2", {}).get("status", "—")
    a5 = rapport.get("_agents", {}).get("agent5", {}).get("status", "—")

    logger.info("=" * 65)
    logger.info("🎉 CYCLE MENSUEL TERMINÉ")
    logger.info(f"   📊 {total} nouveaux articles sauvegardés")
    logger.info(f"   🆔 {fresh_ct} IDs frais transmis aux agents")
    logger.info(f"   🤖 Agent 1 : {a1}")
    logger.info(f"   🤖 Agent 2 : {a2}")
    logger.info(f"   🤖 Agent 5 : {a5}")
    logger.info(f"   📄 Rapport : {report_path}")
    logger.info("=" * 65)

    sys.exit(0 if total >= 0 else 1)


if __name__ == "__main__":
    main()