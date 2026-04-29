"""
ScienceHub ALECSO — Agent 2 : Point d'entrée CLI
Usage :
    python -m agents.agent2_analysis.run --all
    python -m agents.agent2_analysis.run --all --ids 1 2 3
    python -m agents.agent2_analysis.run --all --since 2025-03-01
    python -m agents.agent2_analysis.run --module descriptive
    python -m agents.agent2_analysis.run --module descriptive --ids 1 2 3
    python -m agents.agent2_analysis.run --module temporal --since 2025-03-01
    python -m agents.agent2_analysis.run --module comparative
    python -m agents.agent2_analysis.run --module clustering
    python -m agents.agent2_analysis.run --module regression
    python -m agents.agent2_analysis.run --test-db
"""

import argparse
import json
import sys
from loguru import logger
from utils.config_loader import load_config

MODULES = ["descriptive", "temporal", "comparative", "clustering", "regression"]

# Modules qui ont du sens sur un sous-ensemble d'articles
SUBSET_COMPATIBLE_MODULES = {"descriptive", "temporal", "comparative"}

# Modules qui nécessitent le corpus complet pour être significatifs
FULL_CORPUS_MODULES = {"clustering", "regression"}


def parse_args():
    parser = argparse.ArgumentParser(description="Agent 2 — Analyse statistique")

    # Action principale (mutuellement exclusifs)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--all",     action="store_true", help="Lancer tous les modules")
    group.add_argument("--module",  choices=MODULES,     help="Lancer un module spécifique")
    group.add_argument("--test-db", action="store_true", help="Tester la connexion DB")

    # Filtres de sous-ensemble (optionnels, combinables avec --all ou --module)
    filter_group = parser.add_mutually_exclusive_group()
    filter_group.add_argument(
        "--ids",
        nargs="+", type=int,
        help="IDs articles ciblés (usage pipeline mensuel)"
    )
    filter_group.add_argument(
        "--since",
        metavar="DATE",
        help="Analyser uniquement les articles depuis cette date (format YYYY-MM-DD)"
    )

    return parser.parse_args()


def _warn_full_corpus_modules(modules_requested, has_filter):
    """Avertit si des modules corpus-complet sont lancés avec un filtre."""
    if not has_filter:
        return
    concerned = [m for m in modules_requested if m in FULL_CORPUS_MODULES]
    if concerned:
        logger.warning(
            f"⚠️  Les modules {concerned} sont conçus pour le corpus complet. "
            f"Les résultats sur un sous-ensemble peuvent être peu représentatifs. "
            f"Ils seront quand même exécutés."
        )


def main():
    args = parse_args()
    config = load_config("config/agent2.yaml")

    from agents.agent2_analysis.analysis_engine import AnalysisEngine
    engine = AnalysisEngine(config)

    # ── Test DB ───────────────────────────────────────────────────────
    if args.test_db:
        from database.db import test_connection
        ok = test_connection()
        logger.info(f"Connexion DB : {'OK' if ok else 'ECHEC'}")
        sys.exit(0 if ok else 1)

    # ── Résolution du filtre ──────────────────────────────────────────
    article_ids = args.ids   if args.ids   else None
    since_date  = args.since if args.since else None
    has_filter  = article_ids is not None or since_date is not None

    if has_filter:
        if article_ids:
            logger.info(f"Agent 2 : filtre actif sur {len(article_ids)} article(s) [{article_ids}]")
        else:
            logger.info(f"Agent 2 : filtre actif depuis {since_date}")

    # ── Lancement ─────────────────────────────────────────────────────
    if args.all:
        _warn_full_corpus_modules(MODULES, has_filter)
        logger.info("Lancement de tous les modules Agent 2")
        rapport = engine.run_all(article_ids=article_ids, since_date=since_date)

    else:
        _warn_full_corpus_modules([args.module], has_filter)
        logger.info(f"Lancement module : {args.module}")
        rapport = engine.run_module(
            args.module,
            article_ids=article_ids,
            since_date=since_date,
        )

    logger.info("Rapport :\n" + json.dumps(rapport, ensure_ascii=False, indent=2, default=str))
    sys.exit(0)


if __name__ == "__main__":
    main()