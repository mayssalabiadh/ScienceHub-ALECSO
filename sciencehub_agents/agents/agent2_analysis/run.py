"""

ScienceHub ALECSO — Agent 2 : Point d'entrée CLI
Usage :
    python -m agents.agent2_analysis.run --all
    python -m agents.agent2_analysis.run --module descriptive
    python -m agents.agent2_analysis.run --module temporal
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


def parse_args():
    parser = argparse.ArgumentParser(description="Agent 2 — Analyse statistique")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--all", action="store_true", help="Lancer tous les modules")
    group.add_argument("--module", choices=MODULES, help="Lancer un module spécifique")
    group.add_argument("--test-db", action="store_true", help="Tester la connexion DB")
    return parser.parse_args()


def main():
    args = parse_args()
    config = load_config("config/agent2.yaml")

    # Import ici pour éviter import circulaire
    from agents.agent2_analysis.analysis_engine import AnalysisEngine

    engine = AnalysisEngine(config)

    if args.test_db:
        from database.db import test_connection
        ok = test_connection()
        logger.info(f"Connexion DB : {'OK' if ok else 'ECHEC'}")
        sys.exit(0 if ok else 1)

    if args.all:
        logger.info("Lancement de tous les modules Agent 2")
        rapport = engine.run_all()
    else:
        logger.info(f"Lancement module : {args.module}")
        rapport = engine.run_module(args.module)

    logger.info("Rapport :\n" + json.dumps(rapport, ensure_ascii=False, indent=2, default=str))


if __name__ == "__main__":
    main()