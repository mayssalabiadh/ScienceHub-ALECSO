# agents/agent3_synthesis/config_loader.py
from pathlib import Path
import yaml
from typing import Dict, Any

def load_agent3_config(config_path: str | Path = None) -> Dict[str, Any]:
    """Charge la configuration YAML de l'Agent 3."""
    if config_path is None:
        # Chemin par défaut relatif à la racine du projet
        config_path = Path(__file__).resolve().parent.parent.parent / "config" / "agent3.yaml"
    
    with open(config_path, "r", encoding="utf-8") as f:
        config = yaml.safe_load(f)
    
    # Résoudre les chemins relatifs en absolus (optionnel mais recommandé)
    project_root = Path(__file__).resolve().parent.parent.parent
    for section in ["inputs", "outputs"]:
        if section in config:
            for key, value in config[section].items():
                if isinstance(value, str) and not Path(value).is_absolute():
                    config[section][key] = str(project_root / value)
    
    return config