"""
ScienceHub ALECSO - Agent 1 : CLI
Usage :
    python -m agents.agent1_extraction.run
    python -m agents.agent1_extraction.run --ids 1 2 3
    python -m agents.agent1_extraction.run --all
    python -m agents.agent1_extraction.run --test-db
"""

import argparse
import sys
from pathlib import Path
from loguru import logger
from dotenv import load_dotenv
from utils.logger import setup_logger

load_dotenv()


def parse_args():
    p = argparse.ArgumentParser(description="Agent 1 - Extraction NLP ScienceHub")
    p.add_argument("--config",   default="config/agent1.yaml")
    p.add_argument("--ids",      nargs="+", type=int, help="IDs articles ciblés")
    p.add_argument("--all",      action="store_true", help="Retraiter tout le corpus")
    p.add_argument("--test-db",  action="store_true", help="Tester connexion DB")
    return p.parse_args()


def main():
    args = parse_args()

    # Logger
    setup_logger(log_file="logs/agent1.log", level="INFO")


    logger.remove()
    logger.add("logs/agent1.log", level="INFO")   # force INFO, supprime DEBUG
    logger.add(sys.stderr,        level="WARNING") # console : warnings seulement

    # Test DB uniquement
    if args.test_db:
        from database.db import test_connection
        sys.exit(0 if test_connection() else 1)

    # Vérifier config
    if not Path(args.config).exists():
        logger.error(f"Config introuvable : {args.config}")
        sys.exit(1)

    # Lancer extraction
    from agents.agent1_extraction.entity_extraction import EntityExtractor
    extractor = EntityExtractor.from_config(args.config)
    report    = extractor.run(
        article_ids=args.ids,
        only_unprocessed=not args.all,
    )

    logger.info(f"Rapport : {report}")
    sys.exit(0 if report["failed"] == 0 else 1)


if __name__ == "__main__":
    main()