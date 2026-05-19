"""
Tests unitaires — Agent 5 : Orchestrator
ScienceHub ALECSO

CORRECTIONS v3 :
  - psycopg2 est importé LOCALEMENT dans check_db() et _agent1_entities_exist()
    → on patche via sys.modules["psycopg2"] au lieu de
      "agents.agent5_orchestrator.orchestrator.psycopg2.connect"
"""
import json
import sys
import time
import pytest
from pathlib import Path
from unittest.mock import patch, MagicMock, call


# ================================================================== #
#  Helpers & fixtures                                                  #
# ================================================================== #
def _make_cfg(tmp_path):
    logs_dir = tmp_path / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    return {
        "max_retries"    : 3,
        "retry_backoff"  : [1, 2, 4],
        "freshness_hours": 24,
        "agents"         : {},
        "outputs"        : {
            "agent1_sentinel": str(logs_dir / "agent1.log"),
            "agent2_sentinel": str(tmp_path / "agent2_stats.csv"),
            "agent3_sentinel": str(tmp_path / "agent3_pdf"),
        },
        "log_file": str(logs_dir / "agent5.log"),
    }


def _make_orch(cfg):
    """Instancie Orchestrator en patchant _load_config ET logger.add."""
    with patch("agents.agent5_orchestrator.orchestrator._load_config",
               return_value=cfg), \
         patch("agents.agent5_orchestrator.orchestrator.logger"):
        from agents.agent5_orchestrator.orchestrator import Orchestrator
        return Orchestrator("dummy_path")


@pytest.fixture
def orch(tmp_path):
    return _make_orch(_make_cfg(tmp_path))


def _subprocess_ok():
    r = MagicMock()
    r.returncode = 0
    r.stdout     = "ok"
    r.stderr     = ""
    return r


def _subprocess_fail():
    r = MagicMock()
    r.returncode = 1
    r.stdout     = ""
    r.stderr     = "error"
    return r


def _make_psycopg2_mock(count=None, raise_on_connect=False):
    """
    Fabrique un mock psycopg2 à injecter dans sys.modules.
    count   : valeur retournée par fetchone()[0] (pour COUNT(*))
    raise_on_connect : si True, connect() lève une exception
    """
    mock_psycopg2 = MagicMock()

    if raise_on_connect:
        mock_psycopg2.connect.side_effect = Exception("Connection refused")
    else:
        mock_cursor = MagicMock()
        mock_cursor.__enter__ = lambda s: mock_cursor
        mock_cursor.__exit__  = MagicMock(return_value=False)
        mock_cursor.fetchone.return_value = (count if count is not None else 100,)

        mock_conn = MagicMock()
        mock_conn.cursor.return_value = mock_cursor
        mock_psycopg2.connect.return_value = mock_conn

    return mock_psycopg2


# ================================================================== #
#  1. Vérification connexion PostgreSQL — check_db()                  #
# ================================================================== #
class TestCheckDB:

    def test_check_db_returns_true_on_success(self, orch):
        mock_psycopg2 = _make_psycopg2_mock(count=19762)
        with patch.dict(sys.modules, {"psycopg2": mock_psycopg2}):
            assert orch.check_db() is True

    def test_check_db_returns_false_on_exception(self, orch):
        mock_psycopg2 = _make_psycopg2_mock(raise_on_connect=True)
        with patch.dict(sys.modules, {"psycopg2": mock_psycopg2}):
            assert orch.check_db() is False

    def test_check_db_closes_connection(self, orch):
        mock_psycopg2 = _make_psycopg2_mock(count=100)
        with patch.dict(sys.modules, {"psycopg2": mock_psycopg2}):
            orch.check_db()
        mock_psycopg2.connect.return_value.close.assert_called_once()


# ================================================================== #
#  2. _run_with_retry() — subprocess + backoff                        #
# ================================================================== #
class TestRunWithRetry:

    def test_success_on_first_attempt(self, orch):
        with patch("agents.agent5_orchestrator.orchestrator.subprocess.run",
                   return_value=_subprocess_ok()) as mock_sub, \
             patch("agents.agent5_orchestrator.orchestrator.time.sleep"):
            result = orch._run_with_retry("agent1", "TRACE01")

        assert result["status"]  == "success"
        assert result["retries"] == 1
        assert mock_sub.call_count == 1

    def test_retries_on_failure_then_succeeds(self, orch):
        attempt_count = {"n": 0}

        def side_effect(*args, **kwargs):
            attempt_count["n"] += 1
            return _subprocess_ok() if attempt_count["n"] >= 3 else _subprocess_fail()

        with patch("agents.agent5_orchestrator.orchestrator.subprocess.run",
                   side_effect=side_effect), \
             patch("agents.agent5_orchestrator.orchestrator.time.sleep"):
            result = orch._run_with_retry("agent2", "TRACE02")

        assert result["status"]  == "success"
        assert result["retries"] == 3

    def test_returns_failed_after_all_retries(self, orch):
        with patch("agents.agent5_orchestrator.orchestrator.subprocess.run",
                   return_value=_subprocess_fail()), \
             patch("agents.agent5_orchestrator.orchestrator.time.sleep"):
            result = orch._run_with_retry("agent1", "TRACE03")

        assert result["status"]  == "failed"
        assert result["retries"] == orch.max_retries

    def test_backoff_sleep_called_between_retries(self, orch):
        with patch("agents.agent5_orchestrator.orchestrator.subprocess.run",
                   return_value=_subprocess_fail()), \
             patch("agents.agent5_orchestrator.orchestrator.time.sleep") as mock_sleep:
            orch._run_with_retry("agent1", "TRACE04")

        assert mock_sleep.call_count == orch.max_retries - 1
        sleep_durations = [c[0][0] for c in mock_sleep.call_args_list]
        assert sleep_durations[0] <= sleep_durations[1]

    def test_exception_in_subprocess_handled_as_failure(self, orch):
        with patch("agents.agent5_orchestrator.orchestrator.subprocess.run",
                   side_effect=OSError("command not found")), \
             patch("agents.agent5_orchestrator.orchestrator.time.sleep"):
            result = orch._run_with_retry("agent3", "TRACE05")

        assert result["status"]  == "failed"
        assert result["retries"] == orch.max_retries


# ================================================================== #
#  3. run_pipeline() — DAG et dépendances                             #
# ================================================================== #
class TestRunPipeline:

    def test_pipeline_runs_agents_in_order(self, orch):
        call_order = []

        def track(agent_name, trace_id):
            call_order.append(agent_name)
            return {"status": "success", "retries": 1, "duration": 0.1, "stdout": ""}

        with patch.object(orch, "_outputs_are_fresh", return_value=False), \
             patch.object(orch, "_run_with_retry", side_effect=track), \
             patch.object(orch, "_save_report", return_value=None):
            orch.run_pipeline(force=True)

        assert call_order == ["agent1", "agent2", "agent3"]

    def test_pipeline_agent2_blocked_if_agent1_fails(self, orch):
        def run_side(agent_name, trace_id):
            if agent_name == "agent1":
                return {"status": "failed", "retries": 3, "duration": 0, "error": "crash"}
            return {"status": "success", "retries": 1, "duration": 0.1, "stdout": ""}

        with patch.object(orch, "_outputs_are_fresh", return_value=False), \
             patch.object(orch, "_run_with_retry", side_effect=run_side), \
             patch.object(orch, "_save_report", return_value=None):
            report = orch.run_pipeline(force=True)

        assert report["agent1"]["status"] == "failed"
        assert report.get("agent2", {}).get("status") in ("blocked", None)

    def test_pipeline_agent3_blocked_if_agent2_fails(self, orch):
        def run_side(agent_name, trace_id):
            if agent_name == "agent2":
                return {"status": "failed", "retries": 3, "duration": 0, "error": "crash"}
            return {"status": "success", "retries": 1, "duration": 0.1, "stdout": ""}

        with patch.object(orch, "_outputs_are_fresh", return_value=False), \
             patch.object(orch, "_run_with_retry", side_effect=run_side), \
             patch.object(orch, "_save_report", return_value=None):
            report = orch.run_pipeline(force=True)

        assert report.get("agent3", {}).get("status") in ("blocked", None)

    def test_pipeline_skips_fresh_outputs(self, orch):
        with patch.object(orch, "_outputs_are_fresh", return_value=True), \
             patch.object(orch, "_run_with_retry") as mock_retry, \
             patch.object(orch, "_save_report", return_value=None):
            report = orch.run_pipeline(force=False)

        mock_retry.assert_not_called()
        for agent in ("agent1", "agent2", "agent3"):
            assert report[agent]["status"] == "skipped"

    def test_pipeline_force_ignores_freshness(self, orch):
        with patch.object(orch, "_outputs_are_fresh", return_value=True), \
             patch.object(orch, "_run_with_retry",
                          return_value={"status": "success", "retries": 1,
                                        "duration": 0.1, "stdout": ""}), \
             patch.object(orch, "_save_report", return_value=None):
            report = orch.run_pipeline(force=True)

        for agent in ("agent1", "agent2", "agent3"):
            assert report[agent]["status"] == "success"

    def test_pipeline_report_contains_all_agents(self, orch):
        with patch.object(orch, "_outputs_are_fresh", return_value=False), \
             patch.object(orch, "_run_with_retry",
                          return_value={"status": "success", "retries": 1,
                                        "duration": 0.1, "stdout": ""}), \
             patch.object(orch, "_save_report", return_value=None):
            report = orch.run_pipeline(force=True)

        for agent in ("agent1", "agent2", "agent3"):
            assert agent in report

    def test_pipeline_meta_success_true_on_all_ok(self, orch):
        with patch.object(orch, "_outputs_are_fresh", return_value=False), \
             patch.object(orch, "_run_with_retry",
                          return_value={"status": "success", "retries": 1,
                                        "duration": 0.1, "stdout": ""}), \
             patch.object(orch, "_save_report", return_value=None):
            report = orch.run_pipeline(force=True)

        assert report["_meta"]["success"] is True

    def test_pipeline_meta_success_false_on_failure(self, orch):
        with patch.object(orch, "_outputs_are_fresh", return_value=False), \
             patch.object(orch, "_run_with_retry",
                          return_value={"status": "failed", "retries": 3,
                                        "duration": 0, "error": "crash"}), \
             patch.object(orch, "_save_report", return_value=None):
            report = orch.run_pipeline(force=True)

        assert report["_meta"]["success"] is False


# ================================================================== #
#  4. Rapport JSON — _save_report()                                   #
# ================================================================== #
class TestSaveReport:

    def test_report_json_created(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        cfg  = _make_cfg(tmp_path)
        orch = _make_orch(cfg)

        report = {
            "agent1": {"status": "success", "retries": 1, "duration": 2.0},
            "agent2": {"status": "success", "retries": 1, "duration": 5.0},
            "agent3": {"status": "success", "retries": 1, "duration": 3.0},
            "_meta" : {
                "trace_id"  : "ABCDE123",
                "started_at": "2026-05-01T10:00:00",
                "elapsed_s" : 10.0,
                "success"   : True,
            },
        }
        orch._save_report(report, "ABCDE123")

        reports = list((tmp_path / "logs" / "pipeline_reports").glob("*.json"))
        assert len(reports) == 1

    def test_report_contains_required_meta_fields(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        cfg  = _make_cfg(tmp_path)
        orch = _make_orch(cfg)

        with patch.object(orch, "_outputs_are_fresh", return_value=False), \
             patch.object(orch, "_run_with_retry",
                          return_value={"status": "success", "retries": 1,
                                        "duration": 1.0, "stdout": ""}):
            report = orch.run_pipeline(force=True)

        meta = report["_meta"]
        for field in ("trace_id", "started_at", "elapsed_s", "success"):
            assert field in meta, f"Champ manquant dans _meta : {field}"

    def test_elapsed_s_is_positive(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        cfg  = _make_cfg(tmp_path)
        orch = _make_orch(cfg)

        with patch.object(orch, "_outputs_are_fresh", return_value=False), \
             patch.object(orch, "_run_with_retry",
                          return_value={"status": "success", "retries": 1,
                                        "duration": 0.5, "stdout": ""}):
            report = orch.run_pipeline(force=True)

        assert report["_meta"]["elapsed_s"] >= 0

    def test_two_runs_produce_different_trace_ids(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        cfg  = _make_cfg(tmp_path)
        orch = _make_orch(cfg)

        trace_ids = []
        for _ in range(2):
            with patch.object(orch, "_outputs_are_fresh", return_value=False), \
                 patch.object(orch, "_run_with_retry",
                              return_value={"status": "success", "retries": 1,
                                            "duration": 0.1, "stdout": ""}):
                r = orch.run_pipeline(force=True)
            trace_ids.append(r["_meta"]["trace_id"])

        assert trace_ids[0] != trace_ids[1]

    def test_report_marks_failure_in_meta(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        cfg  = _make_cfg(tmp_path)
        orch = _make_orch(cfg)

        with patch.object(orch, "_outputs_are_fresh", return_value=False), \
             patch.object(orch, "_run_with_retry",
                          return_value={"status": "failed", "retries": 3,
                                        "duration": 0, "error": "crash"}):
            report = orch.run_pipeline(force=True)

        assert report["_meta"]["success"] is False


# ================================================================== #
#  5. Vérification fraîcheur — _outputs_are_fresh()                   #
# ================================================================== #
class TestOutputsFreshness:

    def test_agent2_fresh_when_csv_recent(self, tmp_path):
        cfg      = _make_cfg(tmp_path)
        csv_path = Path(cfg["outputs"]["agent2_sentinel"])
        csv_path.write_text("col\n1\n")

        orch = _make_orch(cfg)
        assert orch._outputs_are_fresh("agent2") is True

    def test_agent2_not_fresh_when_csv_absent(self, tmp_path):
        cfg  = _make_cfg(tmp_path)
        orch = _make_orch(cfg)
        assert orch._outputs_are_fresh("agent2") is False

    def test_agent3_fresh_when_pdf_dir_has_files(self, tmp_path):
        cfg     = _make_cfg(tmp_path)
        pdf_dir = Path(cfg["outputs"]["agent3_sentinel"])
        pdf_dir.mkdir(parents=True)
        (pdf_dir / "report.pdf").write_bytes(b"PDF")

        orch = _make_orch(cfg)
        assert orch._outputs_are_fresh("agent3") is True

    def test_agent3_not_fresh_when_pdf_dir_empty(self, tmp_path):
        cfg     = _make_cfg(tmp_path)
        pdf_dir = Path(cfg["outputs"]["agent3_sentinel"])
        pdf_dir.mkdir(parents=True)

        orch = _make_orch(cfg)
        assert orch._outputs_are_fresh("agent3") is False

    def test_agent1_freshness_uses_db_check(self, tmp_path):
        cfg  = _make_cfg(tmp_path)
        orch = _make_orch(cfg)

        with patch.object(orch, "_agent1_entities_exist", return_value=True):
            assert orch._outputs_are_fresh("agent1") is True

        with patch.object(orch, "_agent1_entities_exist", return_value=False):
            assert orch._outputs_are_fresh("agent1") is False


# ================================================================== #
#  6. _agent1_entities_exist() — vérification table BD               #
# ================================================================== #
class TestAgent1EntitiesExist:

    def test_returns_true_when_entities_found(self, orch):
        mock_psycopg2 = _make_psycopg2_mock(count=373708)
        with patch.dict(sys.modules, {"psycopg2": mock_psycopg2}):
            assert orch._agent1_entities_exist() is True

    def test_returns_false_when_zero_entities(self, orch):
        mock_psycopg2 = _make_psycopg2_mock(count=0)
        with patch.dict(sys.modules, {"psycopg2": mock_psycopg2}):
            assert orch._agent1_entities_exist() is False

    def test_returns_false_on_db_exception(self, orch):
        mock_psycopg2 = _make_psycopg2_mock(raise_on_connect=True)
        with patch.dict(sys.modules, {"psycopg2": mock_psycopg2}):
            assert orch._agent1_entities_exist() is False
