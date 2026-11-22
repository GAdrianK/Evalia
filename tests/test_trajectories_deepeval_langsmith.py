"""Tests unitaires pytest avec mocks LLM et LangSmith pour le Lot 2 (Étape 1.3).

Vérifie hors-ligne (sans clé API) :
1. La conversion d'une `AgentTrajectory` en `LLMTestCase` (`tools_called`, `expected_tools`, `token_cost`, `completion_time`).
2. L'évaluation DeepEval (`ToolCorrectnessMetric`, `ArgumentCorrectnessMetric`, `TaskCompletionMetric`, `StepEfficiencyMetric`, `PlanQualityMetric`, `PlanAdherenceMetric` et `AgentLoopDetectionMetric`) avec un juge LLM mocké.
3. Le comportement fail-closed de `DeepEvalTrajectoryAdapter` en cas d'exception du juge LLM.
4. Le pont LangSmith (`@traceable`, `LANGSMITH_TRACING=true`) et l'export automatique des trajectoires en échec au format dataset de régression JSONL + synchronisation mockée `langsmith.Client.create_example`.
"""

import json
from pathlib import Path
from unittest.mock import MagicMock
import pytest

from evalia.observability import (
    LangSmithObservabilityBridge,
    export_failed_trajectory_to_regression_dataset,
    is_langsmith_tracing_enabled,
    traceable,
)
from evalia.trajectories import (
    AgentTrajectory,
    DeepEvalTrajectoryAdapter,
    DeterministicTrajectoryEvaluator,
    ToolCallRecord,
    convert_to_llm_test_case,
)


def _build_sample_trajectory() -> AgentTrajectory:
    return AgentTrajectory(
        trajectory_id="traj_deepeval_001",
        user_goal="Vérifie l'algorithme de chiffrement et la région RGPD.",
        context=["Données chiffrées en AES-256 et hébergées dans eu-west-3."],
        plan_steps=["Interroger la politique de chiffrement", "Valider la région"],
        tool_calls=[
            ToolCallRecord(
                call_id="call_1",
                tool_name="get_security_spec",
                arguments={"section": "encryption"},
                result_payload={"algorithm": "AES-256", "region": "eu-west-3"},
                result_present=True,
                prompt_tokens=250,
                completion_tokens=50,
                latency_s=0.75,
                thought="Je récupère la spécification de chiffrement.",
            )
        ],
        expected_tools=[
            ToolCallRecord(
                call_id="ref_1",
                tool_name="get_security_spec",
                arguments={"section": "encryption"},
                result_payload={"algorithm": "AES-256", "region": "eu-west-3"},
                result_present=True,
            )
        ],
        final_answer="Le chiffrement est AES-256 et la région est eu-west-3.",
        token_cost_usd=0.00018,
    )


def test_convert_to_llm_test_case_populates_all_fields():
    """Vérifie que `convert_to_llm_test_case` renseigne bien `tools_called`, `expected_tools`, `token_cost` et `completion_time`."""
    traj = _build_sample_trajectory()
    tc = convert_to_llm_test_case(traj, use_native_deepeval_if_installed=False)

    assert tc.input == traj.user_goal
    assert tc.actual_output == traj.final_answer
    assert tc.retrieval_context == traj.context
    assert tc.token_cost == 0.00018
    assert tc.completion_time == 0.75
    assert len(tc.tools_called) == 1
    assert tc.tools_called[0].name == "get_security_spec"
    assert tc.tools_called[0].input_parameters == {"section": "encryption"}
    assert len(tc.expected_tools) == 1
    assert tc.expected_tools[0].name == "get_security_spec"


def test_deepeval_adapter_with_mock_llm_judge():
    """Évalue toutes les métriques DeepEval (incluant AgentLoopDetectionMetric) avec un juge LLM mocké hors-ligne."""
    traj = _build_sample_trajectory()

    mock_scores = {
        "ToolCorrectnessMetric": 1.0,
        "ArgumentCorrectnessMetric": 0.95,
        "TaskCompletionMetric": 0.92,
        "StepEfficiencyMetric": 0.90,
        "PlanQualityMetric": 0.88,
        "PlanAdherenceMetric": 0.94,
        "AgentLoopDetectionMetric": 1.0,
    }
    mock_judge = MagicMock(side_effect=lambda metric_name, _tc: mock_scores[metric_name])

    adapter = DeepEvalTrajectoryAdapter(
        judge_fn=mock_judge,
        include_loop_metric_if_supported=True,
        include_reasoning_metrics=True,
    )
    det_res = DeterministicTrajectoryEvaluator().evaluate(traj)
    final_res = adapter.evaluate(traj, base_result=det_res)

    assert final_res.passed is True
    assert final_res.deepeval_passed is True
    assert final_res.deepeval_scores["ToolCorrectnessMetric"] == 1.0
    assert final_res.deepeval_scores["ArgumentCorrectnessMetric"] == 0.95
    assert final_res.deepeval_scores["TaskCompletionMetric"] == 0.92
    assert final_res.deepeval_scores["StepEfficiencyMetric"] == 0.90
    assert final_res.deepeval_scores["AgentLoopDetectionMetric"] == 1.0
    assert mock_judge.call_count == 7


def test_deepeval_adapter_fails_closed_on_judge_exception():
    """En cas d'exception du juge LLM (OWASP A10:2025), l'adaptateur échoue en mode fermé (`passed=False`)."""
    traj = _build_sample_trajectory()

    def failing_judge(metric_name: str, _tc):
        raise RuntimeError("Simulated LLM judge timeout")

    adapter = DeepEvalTrajectoryAdapter(judge_fn=failing_judge)
    res = adapter.evaluate(traj)

    assert res.passed is False
    assert res.deepeval_passed is False
    assert res.error_message is not None
    assert "RuntimeError" in res.error_message


def test_langsmith_bridge_offline_and_enabled_export_regression_dataset(
    monkeypatch, tmp_path: Path
):
    """Vérifie le fonctionnement hors-ligne sans clé, puis le traçage @traceable et l'export du dataset de régression quand LANGSMITH_TRACING=true."""
    regression_file = tmp_path / "regressions" / "failed_runs.jsonl"

    # 1. Mode désactivé par défaut (LANGSMITH_TRACING non défini)
    monkeypatch.delenv("LANGSMITH_TRACING", raising=False)
    monkeypatch.delenv("LANGSMITH_API_KEY", raising=False)
    assert is_langsmith_tracing_enabled() is False

    recorder = []

    @traceable(name="offline_check", recorder=recorder)
    def compute_value(x: int) -> int:
        return x * 2

    assert compute_value(21) == 42
    assert recorder == []  # Aucun span enregistré quand LANGSMITH_TRACING est désactivé

    # 2. Activation de LANGSMITH_TRACING=true avec mock client LangSmith
    monkeypatch.setenv("LANGSMITH_TRACING", "true")
    monkeypatch.setenv("LANGSMITH_PROJECT", "evalia-ci-test")
    assert is_langsmith_tracing_enabled() is True

    mock_ls_client = MagicMock()
    bridge = LangSmithObservabilityBridge(
        regression_output_path=str(regression_file),
        dataset_name="evalia-regression-suite",
        langsmith_client=mock_ls_client,
    )

    # Trajectoire en échec (appel d'outil en boucle + sans résultat)
    failed_traj = AgentTrajectory(
        trajectory_id="traj_failed_loop_99",
        user_goal="Exécute une requête SQL.",
        tool_calls=[
            ToolCallRecord(
                call_id="c1",
                tool_name="run_query",
                arguments={"sql": "SELECT 1"},
                result_payload=None,
                result_present=False,
            ),
            ToolCallRecord(
                call_id="c2",
                tool_name="run_query",
                arguments={"sql": "SELECT 1"},
                result_payload=None,
                result_present=False,
            ),
        ],
        final_answer="Erreur.",
    )

    det_evaluator = DeterministicTrajectoryEvaluator()
    eval_result = bridge.trace_evaluation(det_evaluator.evaluate, failed_traj)

    assert eval_result.passed is False
    assert len(bridge.recorded_traces) == 1
    assert bridge.recorded_traces[0]["name"] == "evalia_trajectory_evaluation"
    assert bridge.recorded_traces[0]["project"] == "evalia-ci-test"
    assert bridge.recorded_traces[0]["status"] == "completed"

    # Vérifie que le fichier JSONL de régression a bien été créé et peuplé
    assert regression_file.exists()
    lines = regression_file.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 1
    exported = json.loads(lines[0])
    assert exported["trajectory_id"] == "traj_failed_loop_99"
    assert exported["dataset_name"] == "evalia-regression-suite"
    assert exported["metadata"]["loop_detected"] is True

    # Vérifie l'appel au mock client LangSmith
    mock_ls_client.create_example.assert_called_once()
