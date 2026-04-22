"""
ScienceHub ALECSO - Configuration Loguru centralisée
Utilisé par tous les agents
"""

import sys
from pathlib import Path
from loguru import logger


def setup_logger(
    log_file: str = "logs/agent1.log",
    level: str = "INFO",
    rotation: str = "100 MB",
    retention: str = "30 days",
) -> None:
    """
    Configure loguru : console + fichier rotatif.
    À appeler une seule fois au démarrage de chaque agent.
    """
    # Supprimer handler par défaut
    logger.remove()

    # Console : coloré, lisible
    logger.add(
        sys.stdout,
        format="<green>{time:HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan> | {message}",
        level=level,
        colorize=True,
    )

    # Fichier : JSON structuré, rotatif
    Path(log_file).parent.mkdir(parents=True, exist_ok=True)
    logger.add(
        log_file,
        format="{time:YYYY-MM-DD HH:mm:ss} | {level} | {name} | {message}",
        level="DEBUG",
        rotation=rotation,
        retention=retention,
        encoding="utf-8",
    )

    logger.info(f"Logger initialisé → {log_file}")