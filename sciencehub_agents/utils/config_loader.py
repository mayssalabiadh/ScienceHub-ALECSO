"""
ScienceHub ALECSO - Chargement configuration YAML
"""

from pathlib import Path
import yaml
from loguru import logger


def load_config(config_path: str) -> dict:
    """
    Charge un fichier YAML et retourne un dictionnaire.

    Args:
        config_path: Chemin vers le fichier .yaml

    Returns:
        Dictionnaire de configuration

    Raises:
        FileNotFoundError : si le fichier n'existe pas
        yaml.YAMLError   : si le YAML est malformé
    """
    path = Path(config_path)

    if not path.exists():
        raise FileNotFoundError(f"Config introuvable : {path.absolute()}")

    with open(path, "r", encoding="utf-8") as f:
        config = yaml.safe_load(f)

    logger.debug(f"Config chargée : {path}")
    return config