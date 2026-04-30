"""
ScienceHub ALECSO — Agent 2 : Point d'entrée CLI
Usage :
    python -m agents.agent2_analysis.run --all
    python -m agents.agent2_analysis.run --all --ids 1 2 3
    python -m agents.agent2_analysis.run --all --since 2026-03-01
    python -m agents.agent2_analysis.run --module descriptive
    python -m agents.agent2_analysis.run --module descriptive --ids 1 2 3
    python -m agents.agent2_analysis.run --module temporal --since 2026-03-01
    python -m agents.agent2_analysis.run --module comparative
    python -m agents.agent2_analysis.run --module clustering
    python -m agents.agent2_analysis.run --module regression
    python -m agents.agent2_analysis.run --test-db
"""

import argparse
import json
import sys
from pathlib import Path
from loguru import logger
from utils.config_loader import load_config

MODULES = ["descriptive", "temporal", "comparative", "clustering", "regression"]
SUBSET_COMPATIBLE_MODULES = {"descriptive", "temporal", "comparative"}
FULL_CORPUS_MODULES = {"clustering", "regression"}


def parse_args():
    parser = argparse.ArgumentParser(description="Agent 2 — Analyse statistique")

    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--all", action="store_true")
    group.add_argument("--module", choices=MODULES)
    group.add_argument("--test-db", action="store_true")

    filter_group = parser.add_mutually_exclusive_group()
    filter_group.add_argument("--ids", nargs="+", type=int)
    filter_group.add_argument("--ids-file", type=str)
    filter_group.add_argument("--since", metavar="DATE")

    return parser.parse_args()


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
                    raise ValueError("Le fichier doit contenir une liste")
                return [int(i) for i in ids]
            except Exception as e:
                logger.error(f"Erreur lecture IDs file : {e}")
                sys.exit(1)

    return args.ids


def _warn_full_corpus_modules(modules_requested, has_filter):
    if not has_filter:
        return
    concerned = [m for m in modules_requested if m in FULL_CORPUS_MODULES]
    if concerned:
        logger.warning(
            f"⚠️ Modules {concerned} conçus pour corpus complet. Résultats partiels possibles."
        )


def main():
    args = parse_args()
    config = load_config("config/agent2.yaml")

    from agents.agent2_analysis.analysis_engine import AnalysisEngine
    engine = AnalysisEngine(config)

    if args.test_db:
        from database.db import test_connection
        ok = test_connection()
        logger.info(f"Connexion DB : {'OK' if ok else 'ECHEC'}")
        sys.exit(0 if ok else 1)

    article_ids = _load_ids(args)
    since_date = args.since
    has_filter = article_ids is not None or since_date is not None

    if has_filter:
        if article_ids:
            logger.info(f"Filtre sur {len(article_ids)} article(s)")
        else:
            logger.info(f"Filtre depuis {since_date}")

    if args.all:
        _warn_full_corpus_modules(MODULES, has_filter)
        rapport = engine.run_all(article_ids=article_ids, since_date=since_date)
    else:
        _warn_full_corpus_modules([args.module], has_filter)
        rapport = engine.run_module(
            args.module,
            article_ids=article_ids,
            since_date=since_date,
        )

    logger.info("Rapport :\n" + json.dumps(rapport, ensure_ascii=False, indent=2, default=str))
    sys.exit(0)


if __name__ == "__main__":
    main()