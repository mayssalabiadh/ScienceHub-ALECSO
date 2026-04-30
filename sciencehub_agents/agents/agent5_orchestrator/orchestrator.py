"""
Orchestrator — Agent 5
ScienceHub ALECSO

Déclenché à l'ouverture du dashboard ou manuellement.
Lance les agents 1 → 2 → 3 en séquence via subprocess,
avec vérification des sorties, retry backoff et logging structuré.

"""
import os
import sys
import json
import time
import uuid
import subprocess
import yaml
from datetime import datetime
from pathlib import Path
from typing import Dict, List

from loguru import logger


# ================================================================== #
#  Chargement config                                                   #
# ================================================================== #
def _load_config(path: str = "config/agent5.yaml") -> Dict:
    candidates = [
        path,
        os.path.join(os.path.dirname(__file__), "..", "..", path),
        os.path.join(os.path.dirname(__file__), "..", "..", "config", "agent5.yaml"),
    ]
    for p in candidates:
        if os.path.exists(p):
            with open(p, "r", encoding="utf-8") as f:
                return yaml.safe_load(f).get("orchestrator", {})
    logger.warning("[Agent5] config/agent5.yaml introuvable → valeurs par défaut")
    return {}


# ================================================================== #
#  Orchestrator                                                        #
# ================================================================== #
class Orchestrator:
    """
    Chef d'orchestre du pipeline ScienceHub ALECSO.

    Pipeline déclenché :
        Agent 1 (extraction NLP)
        → Agent 2 (analyse statistique)
        → Agent 3 (synthèse + rapports)

    Chaque agent est lancé via subprocess python -m, ce qui garantit
    l'isolation des processus et une vraie gestion des codes de retour.
    """

    def __init__(self, config_path: str = "config/agent5.yaml"):
        cfg = _load_config(config_path)

        # Retry
        self.max_retries  = cfg.get("max_retries", 3)
        self.backoff       = cfg.get("retry_backoff", [1, 2, 4])

        # Fraîcheur des sorties (heures)
        self.freshness_hours = cfg.get("freshness_hours", 24)

        # Commandes agents (configurables, avec valeurs par défaut)
        agents_cfg = cfg.get("agents", {})
        self._agent_commands: Dict[str, List[str]] = {
            "agent1": agents_cfg.get("agent1", [
                sys.executable, "-m", "agents.agent1_extraction.run", "--all"
            ]),
            "agent2": agents_cfg.get("agent2", [
                sys.executable, "-m", "agents.agent2_analysis.run", "--all"
            ]),
            "agent3": agents_cfg.get("agent3", [
                sys.executable, "-m", "agents.agent3_synthesis.run", "--all"
            ]),
        }

        # Fichiers sentinelles (preuves que l'agent a tournée)
        outputs_cfg = cfg.get("outputs", {})
        self._sentinels: Dict[str, str] = {
            "agent1": outputs_cfg.get("agent1_sentinel", "logs/agent1.log"),
            "agent2": outputs_cfg.get("agent2_sentinel", "outputs/agent2/data/descriptive_stats.csv"),
            "agent3": outputs_cfg.get("agent3_sentinel", "outputs/agent3/pdf"),
        }

        # Logs structurés
        log_file = cfg.get("log_file", "logs/agent5.log")
        Path(log_file).parent.mkdir(parents=True, exist_ok=True)
        logger.add(
            log_file,
            rotation="1 day",
            retention="30 days",
            format="{time:YYYY-MM-DD HH:mm:ss} | {level} | {message}",
            level="INFO",
            serialize=False,
        )

    # ================================================================== #
    #  Point d'entrée principal                                           #
    # ================================================================== #
    def run_pipeline(self, force: bool = False) -> Dict:
        """
        Lance le pipeline complet Agent1 → Agent2 → Agent3.

        Args:
            force : si True, relance même si les sorties sont récentes

        Returns:
            Rapport d'exécution {agent: {status, duration, retries, error}}
        """
        trace_id = uuid.uuid4().hex[:8].upper()
        started  = datetime.now()
        report   = {}

        logger.info(f"[Agent5] ═══ Pipeline démarré | trace_id={trace_id} ═══")

        # Séquence DAG : agent1 → agent2 → agent3
        pipeline = ["agent1", "agent2", "agent3"]

        for agent_name in pipeline:
            # Vérifier fraîcheur des sorties
            if not force and self._outputs_are_fresh(agent_name):
                logger.info(
                    f"[Agent5] {agent_name} → sorties récentes "
                    f"(< {self.freshness_hours}h) — ignoré"
                )
                report[agent_name] = {"status": "skipped", "reason": "outputs_fresh"}
                continue

            # Vérifier que les entrées du précédent agent sont disponibles
            if agent_name != "agent1":
                prev = pipeline[pipeline.index(agent_name) - 1]
                if report.get(prev, {}).get("status") not in ("success", "skipped"):
                    logger.error(
                        f"[Agent5] {agent_name} → BLOQUÉ "
                        f"(précédent {prev} en échec)"
                    )
                    report[agent_name] = {
                        "status": "blocked",
                        "reason": f"{prev}_failed",
                    }
                    continue

            # Lancer l'agent avec retry
            result = self._run_with_retry(agent_name, trace_id)
            report[agent_name] = result

            if result["status"] == "failed":
                logger.error(
                    f"[Agent5] {agent_name} → ÉCHEC DÉFINITIF après "
                    f"{result['retries']} tentatives — pipeline interrompu"
                )
                break

        # Rapport final
        elapsed = (datetime.now() - started).total_seconds()
        report["_meta"] = {
            "trace_id":   trace_id,
            "started_at": started.isoformat(),
            "elapsed_s":  round(elapsed, 1),
            "success":    all(
                r.get("status") in ("success", "skipped")
                for k, r in report.items()
                if not k.startswith("_")
            ),
        }

        status = "✅ SUCCÈS" if report["_meta"]["success"] else "❌ ÉCHEC"
        logger.info(
            f"[Agent5] ═══ Pipeline terminé | {status} | "
            f"{elapsed:.1f}s | trace_id={trace_id} ═══"
        )
        self._save_report(report, trace_id)
        return report

    # ================================================================== #
    #  Lancement d'un agent avec retry backoff                            #
    # ================================================================== #
    def _run_with_retry(self, agent_name: str, trace_id: str) -> Dict:
        """Lance un agent via subprocess avec retry exponentiel."""
        cmd      = self._agent_commands[agent_name]
        attempts = 0
        last_err = ""

        logger.info(f"[Agent5] → Lancement {agent_name} | cmd: {' '.join(cmd)}")

        for attempt in range(1, self.max_retries + 1):
            t0 = time.time()
            attempts = attempt

            try:
                # PYTHONUTF8=1 → force UTF-8 sur Windows (évite UnicodeEncodeError cp1252)
                env = os.environ.copy()
                env["PYTHONUTF8"] = "1"
                env["PYTHONIOENCODING"] = "utf-8"

                proc = subprocess.run(
                    cmd,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    cwd=self._project_root(),
                    env=env,
                    timeout=3600,
                )

                duration = round(time.time() - t0, 1)

                if proc.returncode == 0:
                    logger.info(
                        f"[Agent5] {agent_name} → SUCCÈS "
                        f"(tentative {attempt}/{self.max_retries}, {duration}s)"
                    )
                    return {
                        "status":   "success",
                        "retries":  attempt,
                        "duration": duration,
                        "stdout":   proc.stdout[-500:] if proc.stdout else "",
                    }

                # Échec — log stderr
                last_err = proc.stderr[-300:] if proc.stderr else f"code={proc.returncode}"
                logger.warning(
                    f"[Agent5] {agent_name} → échec tentative {attempt} "
                    f"(code={proc.returncode}) : {last_err[:100]}"
                )

            except Exception as e:
                duration = round(time.time() - t0, 1)
                last_err = str(e)
                logger.warning(
                    f"[Agent5] {agent_name} → exception tentative {attempt}: {e}"
                )

            # Backoff avant prochain essai
            if attempt < self.max_retries:
                wait = self.backoff[min(attempt - 1, len(self.backoff) - 1)]
                logger.info(f"[Agent5] Attente {wait}s avant retry...")
                time.sleep(wait)

        return {
            "status":   "failed",
            "retries":  attempts,
            "duration": 0,
            "error":    last_err,
        }

    # ================================================================== #
    #  Vérification fraîcheur des sorties                                 #
    # ================================================================== #
    def _outputs_are_fresh(self, agent_name: str) -> bool:
        """
        Vérifie si les sorties d'un agent sont récentes et valides.
        - agent1 : vérifie la table extracted_entities en BD (pas le log)
        - agent2 : vérifie descriptive_stats.csv
        - agent3 : vérifie le dossier pdf
        """
        # Agent 1 : vérification via PostgreSQL (le log existe même en cas d'échec)
        if agent_name == "agent1":
            return self._agent1_entities_exist()

        sentinel = self._sentinels.get(agent_name, "")
        if not sentinel:
            return False

        path = Path(sentinel)
        if not path.exists():
            return False

        if path.is_dir():
            files = list(path.glob("*"))
            if not files:
                return False
            mtime = max(f.stat().st_mtime for f in files)
        else:
            mtime = path.stat().st_mtime

        age_hours = (time.time() - mtime) / 3600
        return age_hours < self.freshness_hours

    def _agent1_entities_exist(self) -> bool:
        """
        Vérifie que la table extracted_entities contient des données récentes.
        C'est le seul moyen fiable de savoir si Agent 1 a réellement réussi.
        """
        try:
            import psycopg2
            from dotenv import load_dotenv
            load_dotenv()
            conn = psycopg2.connect(
                host=os.getenv("POSTGRES_HOST"),
                port=int(os.getenv("POSTGRES_PORT")),
                dbname=os.getenv("POSTGRES_DB"),
                user=os.getenv("POSTGRES_USER"),
                password=os.getenv("POSTGRES_PASSWORD"),
            )
            with conn.cursor() as cur:
                cur.execute("""SELECT COUNT(*) FROM extracted_entities WHERE created_at >= NOW() - INTERVAL %s """, (f"{self.freshness_hours} hours",))
                count = cur.fetchone()[0]
            conn.close()
            if count > 0:
                logger.debug(f"[Agent5] extracted_entities : {count} entités → agent1 OK")
                return True
            logger.debug("[Agent5] extracted_entities vide → agent1 doit tourner")
            return False
        except Exception as e:
            logger.warning(f"[Agent5] Vérification extracted_entities échouée : {e}")
            return False

    # ================================================================== #
    #  Vérification santé DB                                              #
    # ================================================================== #
    def check_db(self) -> bool:
        """
        Vérifie la connexion PostgreSQL directement en Python.
        N'utilise pas subprocess pour éviter le timeout lié au chargement
        des modèles NLP (TensorFlow, spaCy, BERT) d'Agent 1.
        """
        try:
            import psycopg2
            from dotenv import load_dotenv
            load_dotenv()
            conn = psycopg2.connect(
                host=os.getenv("POSTGRES_HOST"),
                port=int(os.getenv("POSTGRES_PORT")),
                dbname=os.getenv("POSTGRES_DB"),
                user=os.getenv("POSTGRES_USER"),
                password=os.getenv("POSTGRES_PASSWORD"),
                connect_timeout=5,
            )
            with conn.cursor() as cur:
                cur.execute("SELECT COUNT(*) FROM articles")
                count = cur.fetchone()[0]
            conn.close()
            logger.success(f"[Agent5] Connexion PostgreSQL validée ({count} articles)")
            return True
        except Exception as e:
            logger.error(f"[Agent5] Connexion DB échouée : {e}")
            return False

    # ================================================================== #
    #  Sauvegarde du rapport                                              #
    # ================================================================== #
    def _save_report(self, report: Dict, trace_id: str):
        """Sauvegarde le rapport d'exécution en JSON."""
        out_dir = Path("logs/pipeline_reports")
        out_dir.mkdir(parents=True, exist_ok=True)
        path = out_dir / f"report_{trace_id}.json"
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(report, f, ensure_ascii=False, indent=2, default=str)
            logger.debug(f"[Agent5] Rapport sauvegardé : {path}")
        except Exception as e:
            logger.warning(f"[Agent5] Sauvegarde rapport échouée : {e}")

    # ================================================================== #
    #  Racine du projet                                                    #
    # ================================================================== #
    @staticmethod
    def _project_root() -> str:
        """Retourne la racine du projet (dossier contenant config/)."""
        current = Path(__file__).resolve()
        for parent in current.parents:
            if (parent / "config").exists():
                return str(parent)
        return str(Path.cwd())