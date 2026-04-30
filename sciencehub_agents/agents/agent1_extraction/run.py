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
import json
from pathlib import Path
from loguru import logger
from dotenv import load_dotenv
from utils.logger import setup_logger

load_dotenv()


def parse_args():
    p = argparse.ArgumentParser(description="Agent 1 - Extraction NLP ScienceHub")
    p.add_argument("--config", default="config/agent1.yaml")

    group = p.add_mutually_exclusive_group()
    group.add_argument("--ids", nargs="+", type=int, help="IDs articles ciblés")
    group.add_argument("--ids-file", type=str, help="Fichier JSON contenant les IDs")

    p.add_argument("--all", action="store_true", help="Retraiter tout le corpus")
    p.add_argument("--test-db", action="store_true", help="Tester connexion DB")
    return p.parse_args()


def _load_ids(args):
    if args.ids_file:
        path = Path(args.ids_file)
        if not path.exists():
            logger.error(f"Fichier IDs introuvable : {path}")
            sys.exit(1)

        with open(path) as f:
            try:
                ids = json.load(f)
                if not isinstance(ids, list):
                    raise ValueError("Le fichier doit contenir une liste d'IDs")
                return [int(i) for i in ids]
            except Exception as e:
                logger.error(f"Erreur lecture IDs file : {e}")
                sys.exit(1)

    return args.ids


def main():
    args = parse_args()

    setup_logger(log_file="logs/agent1.log", level="INFO")

    logger.remove()
    logger.add("logs/agent1.log", level="INFO")
    logger.add(sys.stderr, level="WARNING")

    if args.test_db:
        from database.db import test_connection
        sys.exit(0 if test_connection() else 1)

    if not Path(args.config).exists():
        logger.error(f"Config introuvable : {args.config}")
        sys.exit(1)

    article_ids = _load_ids(args)

    from agents.agent1_extraction.entity_extraction import EntityExtractor
    extractor = EntityExtractor.from_config(args.config)

    report = extractor.run(
        article_ids=article_ids,
        only_unprocessed=not args.all,
    )

    logger.info(f"Rapport : {report}")
    sys.exit(0 if report["failed"] == 0 else 1)


if __name__ == "__main__":
    main()