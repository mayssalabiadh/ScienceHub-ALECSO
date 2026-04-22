import sys
import subprocess
import logging
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

logger = logging.getLogger("pipeline")


def run(script, args=None):
    cmd = [sys.executable, str(BASE_DIR / script)]
    if args:
        cmd += args

    logger.info(f"RUN: {' '.join(cmd)}")

    result = subprocess.run(
        cmd,
        cwd=str(BASE_DIR),
        text=True
    )

    if result.returncode != 0:
        raise RuntimeError(f"FAILED: {script}")

    return result.returncode


def main():
    logger.info("=" * 60)
    logger.info("FULL PIPELINE START")
    logger.info("=" * 60)

    try:
        # 1. Bootstrap initial (10 ans)
        run("bootstrap.py")

        # 2. Download PDFs
        run("download_pdfs.py")

        # 3. Cleaning
        run("clean_and_verify.py")

        # 4. Enrichment
        run("enrich_data.py")

        # 5. Fix quality
        run("fix_quality.py")

        # 6. Recalculate scores
        run("recalculate_score.py")

        # 7. Agent 5 (via module python)
        run(
            "-m",
            ["agents.agent5_orchestrator.run", "--force"]
        )

        logger.info("=" * 60)
        logger.info("PIPELINE SUCCESS")
        logger.info("=" * 60)

    except Exception as e:
        logger.error(f"PIPELINE FAILED: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()