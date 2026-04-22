"""
run.py — Agent 5 : Orchestration
ScienceHub ALECSO

Usage CLI :
    python -m agents.agent5_orchestrator.run            # pipeline auto (skip si récent)
    python -m agents.agent5_orchestrator.run --force    # forcer relance complète
    python -m agents.agent5_orchestrator.run --check-db # tester DB uniquement
    python -m agents.agent5_orchestrator.run --status   # afficher état des sorties

Usage depuis le dashboard (Streamlit) :
    from agents.agent5_orchestrator.run import run_pipeline_if_needed
    report = run_pipeline_if_needed()
"""
import argparse
import json
import sys
from loguru import logger

from agents.agent5_orchestrator.orchestrator import Orchestrator


# ================================================================== #
#  Fonction appelable depuis le dashboard Streamlit                    #
# ================================================================== #
def run_pipeline_if_needed(force: bool = False, config_path: str = "config/agent5.yaml") -> dict:
    """
    Point d'entrée appelé à l'ouverture du dashboard.
    Lance le pipeline si les sorties sont absentes ou trop anciennes.

    Args:
        force       : forcer la relance même si tout est récent
        config_path : chemin vers agent5.yaml

    Returns:
        Rapport d'exécution (dict)
    """
    orch = Orchestrator(config_path=config_path)

    # Vérifier DB avant tout
    if not orch.check_db():
        logger.error("[Agent5] DB inaccessible — pipeline annulé")
        return {"_meta": {"success": False, "error": "db_unavailable"}}

    return orch.run_pipeline(force=force)


# ================================================================== #
#  CLI                                                                 #
# ================================================================== #
def parse_args():
    p = argparse.ArgumentParser(
        description="Agent 5 — Orchestration pipeline ScienceHub ALECSO"
    )
    p.add_argument(
        "--force",
        action="store_true",
        help="Forcer la relance de tous les agents même si les sorties sont récentes",
    )
    p.add_argument(
        "--check-db",
        action="store_true",
        help="Vérifier la connexion PostgreSQL uniquement",
    )
    p.add_argument(
        "--status",
        action="store_true",
        help="Afficher l'état des sorties de chaque agent",
    )
    p.add_argument(
        "--config",
        default="config/agent5.yaml",
        help="Chemin vers la configuration (défaut: config/agent5.yaml)",
    )
    return p.parse_args()


def _print_status(orch: Orchestrator):
    """Affiche l'état de fraîcheur des sorties de chaque agent."""
    print("\n═══ ÉTAT DES SORTIES ═══")
    for agent_name, sentinel in orch._sentinels.items():
        fresh = orch._outputs_are_fresh(agent_name)
        icon  = "✅" if fresh else "⚠️ "
        print(f"  {icon} {agent_name:10} → {'récent' if fresh else 'absent / expiré'} ({sentinel})")
    print()


def main():
    args  = parse_args()
    orch  = Orchestrator(config_path=args.config)

    # ── Mode vérification DB ────────────────────────────────────────
    if args.check_db:
        ok = orch.check_db()
        sys.exit(0 if ok else 1)

    # ── Mode statut ─────────────────────────────────────────────────
    if args.status:
        _print_status(orch)
        sys.exit(0)

    # ── Vérification DB avant pipeline ──────────────────────────────
    if not orch.check_db():
        logger.error("[Agent5] Connexion DB impossible — pipeline annulé")
        sys.exit(1)

    # ── Pipeline principal ──────────────────────────────────────────
    report = orch.run_pipeline(force=args.force)

    # Afficher résumé
    print("\n═══ RAPPORT PIPELINE ═══")
    for agent, result in report.items():
        if agent.startswith("_"):
            continue
        status = result.get("status", "?")
        icon   = {"success": "✅", "skipped": "⏭️ ", "failed": "❌", "blocked": "🔒"}.get(status, "❓")
        dur    = f"{result.get('duration', 0):.1f}s" if result.get("duration") else ""
        retry  = f"(tentative {result.get('retries',1)})" if result.get("retries", 1) > 1 else ""
        err    = f"→ {result.get('error','')[:80]}" if result.get("error") else ""
        print(f"  {icon} {agent:10} {status:8} {dur:6} {retry} {err}")

    meta = report.get("_meta", {})
    print(f"\n  ⏱️  Durée totale : {meta.get('elapsed_s', 0):.1f}s")
    print(f"  🔑 Trace ID    : {meta.get('trace_id', 'N/A')}")
    print()

    sys.exit(0 if meta.get("success") else 1)


if __name__ == "__main__":
    main()