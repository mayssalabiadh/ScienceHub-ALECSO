# start.py — Lanceur robuste pour ScienceHub ALECSO
import argparse
import os
import subprocess
import sys
from pathlib import Path
from loguru import logger


def main():
    parser = argparse.ArgumentParser(description="ScienceHub ALECSO — Dashboard Launcher")
    parser.add_argument("--port",    type=int, default=8501,    help="Port du serveur Streamlit")
    parser.add_argument("--address", type=str, default="0.0.0.0", help="Adresse d'écoute")
    parser.add_argument("--dev",     action="store_true",        help="Mode développement (rechargement auto)")
    args = parser.parse_args()

    dashboard_path = Path(__file__).parent / "agents" / "agent3_synthesis" / "dashboard.py"

    if not dashboard_path.exists():
        logger.error(f"❌ Dashboard introuvable : {dashboard_path}")
        sys.exit(1)

    logger.info("=" * 60)
    logger.info("ScienceHub ALECSO — Dashboard")
    logger.info(f"Accessible sur : http://localhost:{args.port}")
    logger.info(f"Dashboard path : {dashboard_path.resolve()}")
    logger.info("Ctrl+C pour arrêter")
    logger.info("=" * 60)

    # Commande Streamlit avec options robustes
    cmd = [
        sys.executable, "-m", "streamlit", "run",
        str(dashboard_path),
        "--server.port",         str(args.port),
        "--server.address",      args.address,
        "--server.headless",     "true",
        "--browser.gatherUsageStats", "false",
        "--server.enableCORS",   "false",
        "--server.enableXsrfProtection", "false",
    ]

    if args.dev:
        cmd += ["--server.runOnSave", "true"]

    # Environnement avec UTF-8 forcé
    env = {
        **os.environ,
        "PYTHONUTF8":        "1",
        "PYTHONIOENCODING":  "utf-8",
    }

    process = None
    try:
        process = subprocess.Popen(
            cmd,
            stdout=sys.stdout,
            stderr=sys.stderr,
            env=env,
        )
        process.wait()

    except KeyboardInterrupt:
        logger.info("🛑 Arrêt demandé par l'utilisateur...")
        if process is not None:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
    except Exception as e:
        logger.error(f"❌ Erreur lors du lancement : {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()