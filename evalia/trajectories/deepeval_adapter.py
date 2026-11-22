"""Adaptateur DeepEval pour l'évaluation sémantique et multi-couches des trajectoires d'agents (Lot 2 — Étape 1.3).

Fonctionnalités :
1. Conversion d'`AgentTrajectory` en `LLMTestCase` (avec `tools_called`, `expected_tools`, `token_cost`, `completion_time`).
2. Évaluation via `ToolCorrectnessMetric`, `ArgumentCorrectnessMetric`, `TaskCompletionMetric`, `StepEfficiencyMetric`,
   ainsi que `PlanQualityMetric`, `PlanAdherenceMetric` et `AgentLoopDetectionMetric` (si DeepEval >= 4.1.0 est installé).
3. Support complet des mocks LLM pour exécution 100 % hors-ligne dans `pytest` sans clé API, avec comportement fail-closed.
"""

from __future__ import annotations

import json
import logging
from typing import Any, Callable, Dict, List, Optional, Protocol, Sequence, Union
from pydantic import BaseModel, ConfigDict, Field

from evalia.trajectories.schemas import (
    AgentTrajectory,
    ToolCallRecord,
    TrajectoryEvalResult,
)

logger = logging.getLogger("evalia.trajectories.deepeval_adapter")


# ---------------------------------------------------------------------------
# Représentation typée compatible `deepeval.test_case.ToolCall` & `LLMTestCase`
# ---------------------------------------------------------------------------


class DeepEvalToolCall(BaseModel):
    """Structure compatible avec `deepeval.test_case.ToolCall`."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(..., description="Nom de l'outil appelé.")
    input_parameters: Dict[str, Any] = Field(
        default_factory=dict,
        description="Paramètres d'entrée passés à l'outil.",
    )
    output: Optional[Any] = Field(
        default=None,
        description="Résultat retourné par l'outil.",
    )
    description: Optional[str] = Field(
        default=None,
        description="Contexte ou pensée associée à l'appel.",
    )


class DeepEvalLLMTestCase(BaseModel):
    """Structure compatible avec `deepeval.test_case.LLMTestCase`."""

    model_config = ConfigDict(extra="forbid")

    input: str = Field(..., description="Objectif / prompt utilisateur.")
    actual_output: str = Field(..., description="Réponse finale de l'agent.")
    retrieval_context: List[str] = Field(
        default_factory=list,
        description="Contexte documentaire récupéré.",
    )
    tools_called: List[DeepEvalToolCall] = Field(
        default_factory=list,
        description="Liste des outils effectivement appelés par l'agent.",
    )
    expected_tools: List[DeepEvalToolCall] = Field(
        default_factory=list,
        description="Liste des outils attendus en référence.",
    )
    token_cost: float = Field(
        default=0.0,
        ge=0.0,
        description="Coût en USD des jetons consommés.",
    )
    completion_time: float = Field(
        default=0.0,
        ge=0.0,
        description="Temps total d'exécution en secondes.",
    )
    additional_metadata: Dict[str, Any] = Field(
        default_factory=dict,
        description="Métadonnées additionnelles (plan_steps, trajectory_id, total_tokens).",
    )


def convert_to_llm_test_case(
    trajectory: AgentTrajectory,
    use_native_deepeval_if_installed: bool = True,
) -> Any:
    """Convertit un `AgentTrajectory` en `LLMTestCase` DeepEval (ou `DeepEvalLLMTestCase` typé Pydantic v2).

    Peuple explicitement `tools_called`, `expected_tools`, `token_cost` et `completion_time`.
    """
    tools_called_models = [
        DeepEvalToolCall(
            name=tc.tool_name,
            input_parameters=tc.arguments,
            output=tc.result_payload if tc.has_executed_pair else None,
            description=tc.thought,
        )
        for tc in trajectory.tool_calls
    ]
    expected_tools_models = [
        DeepEvalToolCall(
            name=tc.tool_name,
            input_parameters=tc.arguments,
            output=tc.result_payload,
            description=tc.thought,
        )
        for tc in trajectory.expected_tools
    ]

    if use_native_deepeval_if_installed:
        try:
            from deepeval.test_case import LLMTestCase, ToolCall  # type: ignore

            native_tools_called = [
                ToolCall(
                    name=tc.name,
                    input_parameters=tc.input_parameters,
                    output=tc.output,
                    description=tc.description,
                )
                for tc in tools_called_models
            ]
            native_expected_tools = [
                ToolCall(
                    name=tc.name,
                    input_parameters=tc.input_parameters,
                    output=tc.output,
                    description=tc.description,
                )
                for tc in expected_tools_models
            ]
            return LLMTestCase(
                input=trajectory.user_goal,
                actual_output=trajectory.final_answer,
                retrieval_context=trajectory.context,
                tools_called=native_tools_called,
                expected_tools=native_expected_tools,
                token_cost=trajectory.token_cost_usd,
                completion_time=trajectory.total_latency_s,
                additional_metadata={
                    "trajectory_id": trajectory.trajectory_id,
                    "plan_steps": trajectory.plan_steps,
                    "total_tokens": trajectory.total_tokens,
                },
            )
        except Exception:
            pass

    return DeepEvalLLMTestCase(
        input=trajectory.user_goal,
        actual_output=trajectory.final_answer,
        retrieval_context=trajectory.context,
        tools_called=tools_called_models,
        expected_tools=expected_tools_models,
        token_cost=trajectory.token_cost_usd,
        completion_time=trajectory.total_latency_s,
        additional_metadata={
            "trajectory_id": trajectory.trajectory_id,
            "plan_steps": trajectory.plan_steps,
            "total_tokens": trajectory.total_tokens,
        },
    )


# ---------------------------------------------------------------------------
# Protocole & Implémentations des Métriques DeepEval (Couches Raisonnement, Action, Exécution)
# ---------------------------------------------------------------------------


class MetricEvaluatorProtocol(Protocol):
    """Protocole standard pour une métrique compatible DeepEval."""

    name: str
    threshold: float
    score: float
    reason: str

    def measure(self, test_case: Any) -> float:
        ...

    def is_successful(self) -> bool:
        ...


JudgeCallable = Callable[[str, Any], float]


class _BaseTrajectoryDeepEvalMetric:
    """Classe de base pour les métriques DeepEval avec support d'un juge LLM injectable/mockable."""

    def __init__(
        self,
        name: str,
        threshold: float = 0.80,
        judge_fn: Optional[JudgeCallable] = None,
    ):
        self.name = name
        self.threshold = threshold
        self.judge_fn = judge_fn
        self.score: float = 0.0
        self.reason: str = ""
        self.success: bool = False

    def _compute_default_score(self, test_case: Any) -> Tuple[float, str]:
        raise NotImplementedError

    def measure(self, test_case: Any) -> float:
        if self.judge_fn is not None:
            raw_score = float(self.judge_fn(self.name, test_case))
            self.score = round(max(0.0, min(1.0, raw_score)), 4)
            self.reason = f"Score évalué par juge LLM injecté ({self.name}={self.score})."
        else:
            raw_score, reason = self._compute_default_score(test_case)
            self.score = round(max(0.0, min(1.0, raw_score)), 4)
            self.reason = reason
        self.success = self.score >= self.threshold
        return self.score

    def is_successful(self) -> bool:
        return bool(self.success)


class ToolCorrectnessMetric(_BaseTrajectoryDeepEvalMetric):
    """Couche Action : vérifie que les bons outils (`expected_tools`) ont été sélectionnés."""

    def __init__(self, threshold: float = 0.85, judge_fn: Optional[JudgeCallable] = None):
        super().__init__(name="ToolCorrectnessMetric", threshold=threshold, judge_fn=judge_fn)

    def _compute_default_score(self, test_case: Any) -> Tuple[float, str]:
        called = [t.name for t in getattr(test_case, "tools_called", [])]
        expected = [t.name for t in getattr(test_case, "expected_tools", [])]
        if not expected:
            score = 1.0 if called else 0.0
            return score, "Aucun expected_tools spécifié ; présence d'appels vérifiée."
        matched = sum(1 for exp_name in expected if exp_name in called)
        score = matched / len(expected)
        return score, f"{matched}/{len(expected)} outils attendus ont été appelés."


class ArgumentCorrectnessMetric(_BaseTrajectoryDeepEvalMetric):
    """Couche Action : vérifie la pertinence et l'exactitude des paramètres passés aux outils."""

    def __init__(self, threshold: float = 0.85, judge_fn: Optional[JudgeCallable] = None):
        super().__init__(name="ArgumentCorrectnessMetric", threshold=threshold, judge_fn=judge_fn)

    def _compute_default_score(self, test_case: Any) -> Tuple[float, str]:
        called = getattr(test_case, "tools_called", [])
        expected = getattr(test_case, "expected_tools", [])
        if not called:
            return (1.0, "Aucun appel d'outil à vérifier.") if not expected else (0.0, "Aucun outil appelé.")
        if not expected:
            valid = sum(1 for tc in called if getattr(tc, "input_parameters", None) and tc.output is not None)
            return valid / len(called), f"{valid}/{len(called)} appels disposent d'arguments et d'un résultat."

        matched_args = 0
        for exp in expected:
            for act in called:
                if act.name == exp.name and act.input_parameters == exp.input_parameters and act.output is not None:
                    matched_args += 1
                    break
        score = matched_args / len(expected)
        return score, f"{matched_args}/{len(expected)} appels ont des arguments exacts et un résultat exécuté."


class TaskCompletionMetric(_BaseTrajectoryDeepEvalMetric):
    """Couche Exécution : évalue l'atteinte réelle de l'objectif utilisateur (`user_goal` vs `actual_output`)."""

    def __init__(self, threshold: float = 0.85, judge_fn: Optional[JudgeCallable] = None):
        super().__init__(name="TaskCompletionMetric", threshold=threshold, judge_fn=judge_fn)

    def _compute_default_score(self, test_case: Any) -> Tuple[float, str]:
        actual_output = str(getattr(test_case, "actual_output", "") or "").strip()
        called = getattr(test_case, "tools_called", [])
        if not actual_output:
            return 0.0, "Réponse finale vide : objectif non atteint."
        has_valid_outputs = all(getattr(tc, "output", None) is not None for tc in called)
        score = 1.0 if has_valid_outputs else 0.5
        return score, "Objectif complété avec réponse finale et retours d'outils."


class StepEfficiencyMetric(_BaseTrajectoryDeepEvalMetric):
    """Couche Exécution : évalue l'efficience du chemin (absence d'étapes redondantes ou superflues)."""

    def __init__(self, threshold: float = 0.80, judge_fn: Optional[JudgeCallable] = None):
        super().__init__(name="StepEfficiencyMetric", threshold=threshold, judge_fn=judge_fn)

    def _compute_default_score(self, test_case: Any) -> Tuple[float, str]:
        called = getattr(test_case, "tools_called", [])
        expected = getattr(test_case, "expected_tools", [])
        if not called:
            return 1.0, "0 étape superflue."
        unique_signatures = {
            f"{tc.name}::{json.dumps(tc.input_parameters, sort_keys=True, default=str)}"
            for tc in called
        }
        redundancy_ratio = len(unique_signatures) / len(called)
        if expected and len(called) > len(expected):
            length_ratio = len(expected) / len(called)
            score = min(redundancy_ratio, length_ratio)
        else:
            score = redundancy_ratio
        return score, f"Efficience des étapes = {score:.2f} ({len(unique_signatures)} uniques sur {len(called)} appels)."


class PlanQualityMetric(_BaseTrajectoryDeepEvalMetric):
    """Couche Raisonnement : évalue la qualité du plan initial (`plan_steps`)."""

    def __init__(self, threshold: float = 0.80, judge_fn: Optional[JudgeCallable] = None):
        super().__init__(name="PlanQualityMetric", threshold=threshold, judge_fn=judge_fn)

    def _compute_default_score(self, test_case: Any) -> Tuple[float, str]:
        metadata = getattr(test_case, "additional_metadata", {}) or {}
        plan_steps = metadata.get("plan_steps") or []
        if not plan_steps:
            return 1.0, "Aucun plan explicite requis."
        non_empty = [s for s in plan_steps if str(s).strip()]
        score = len(non_empty) / len(plan_steps)
        return score, f"Plan structuré en {len(non_empty)} étapes."


class PlanAdherenceMetric(_BaseTrajectoryDeepEvalMetric):
    """Couche Raisonnement : évalue l'adhérence des actions de l'agent à son plan."""

    def __init__(self, threshold: float = 0.80, judge_fn: Optional[JudgeCallable] = None):
        super().__init__(name="PlanAdherenceMetric", threshold=threshold, judge_fn=judge_fn)

    def _compute_default_score(self, test_case: Any) -> Tuple[float, str]:
        metadata = getattr(test_case, "additional_metadata", {}) or {}
        plan_steps = metadata.get("plan_steps") or []
        called = getattr(test_case, "tools_called", [])
        if not plan_steps:
            return 1.0, "Aucun plan explicite à comparer."
        if not called:
            return 0.0, "Plan formulé mais aucun outil exécuté."
        score = min(1.0, len(called) / len(plan_steps))
        return score, f"Adhérence au plan : {len(called)} actions pour {len(plan_steps)} étapes planifiées."


class AgentLoopDetectionMetric(_BaseTrajectoryDeepEvalMetric):
    """Couche Exécution (DeepEval >= 4.1.0) : détection de boucles d'agent au format métrique DeepEval."""

    def __init__(self, threshold: float = 1.0, judge_fn: Optional[JudgeCallable] = None):
        super().__init__(name="AgentLoopDetectionMetric", threshold=threshold, judge_fn=judge_fn)

    def _compute_default_score(self, test_case: Any) -> Tuple[float, str]:
        called = getattr(test_case, "tools_called", [])
        if len(called) < 2:
            return 1.0, "Aucune boucle détectée."
        sigs = [
            f"{tc.name}::{json.dumps(tc.input_parameters, sort_keys=True, default=str)}"
            for tc in called
        ]
        if len(set(sigs)) < len(sigs):
            return 0.0, "Boucle détectée dans les appels d'outils."
        return 1.0, "Aucune boucle détectée."


def is_deepeval_loop_metric_available() -> bool:
    """Vérifie dynamiquement si `deepeval >= 4.1.0` expose `AgentLoopDetectionMetric`."""
    try:
        import deepeval  # type: ignore
        from packaging.version import Version

        ver_str = getattr(deepeval, "__version__", "0.0.0")
        if Version(ver_str) >= Version("4.1.0"):
            return True
        return hasattr(deepeval.metrics, "AgentLoopDetectionMetric")
    except Exception:
        return False


class DeepEvalTrajectoryAdapter:
    """Adaptateur orchestrant les métriques DeepEval sur une `AgentTrajectory` en mode fail-closed."""

    def __init__(
        self,
        metrics: Optional[Sequence[MetricEvaluatorProtocol]] = None,
        judge_fn: Optional[JudgeCallable] = None,
        include_loop_metric_if_supported: bool = True,
        include_reasoning_metrics: bool = True,
    ):
        if metrics is not None:
            self.metrics: List[MetricEvaluatorProtocol] = list(metrics)
        else:
            default_metrics: List[MetricEvaluatorProtocol] = [
                ToolCorrectnessMetric(judge_fn=judge_fn),
                ArgumentCorrectnessMetric(judge_fn=judge_fn),
                TaskCompletionMetric(judge_fn=judge_fn),
                StepEfficiencyMetric(judge_fn=judge_fn),
            ]
            if include_reasoning_metrics:
                default_metrics.extend(
                    [
                        PlanQualityMetric(judge_fn=judge_fn),
                        PlanAdherenceMetric(judge_fn=judge_fn),
                    ]
                )
            if include_loop_metric_if_supported and (
                is_deepeval_loop_metric_available() or judge_fn is not None
            ):
                default_metrics.append(AgentLoopDetectionMetric(judge_fn=judge_fn))
            self.metrics = default_metrics

    def evaluate(
        self,
        trajectory: AgentTrajectory,
        base_result: Optional[TrajectoryEvalResult] = None,
    ) -> TrajectoryEvalResult:
        """Convertit la trajectoire en `LLMTestCase` et exécute chaque métrique DeepEval en mode fail-closed.

        Args:
            trajectory: Trajectoire d'agent à évaluer.
            base_result: Résultat déterministe préalable à enrichir (si fourni).

        Returns:
            `TrajectoryEvalResult` enrichi avec `deepeval_scores` et `deepeval_passed`.
        """
        result = (
            base_result.model_copy(deep=True)
            if base_result is not None
            else TrajectoryEvalResult(
                trajectory_id=trajectory.trajectory_id,
                passed=True,
                pydantic_validity_rate=1.0,
            )
        )

        try:
            test_case = convert_to_llm_test_case(trajectory)
            scores: Dict[str, float] = {}
            all_metrics_passed = True

            for metric in self.metrics:
                score_val = float(metric.measure(test_case))
                scores[metric.name] = round(score_val, 4)
                if not metric.is_successful():
                    all_metrics_passed = False

            result.deepeval_scores = scores
            result.deepeval_passed = all_metrics_passed
            result.passed = bool(result.passed and all_metrics_passed)
            return result

        except Exception as exc:
            logger.error("Échec fail-closed dans DeepEvalTrajectoryAdapter: %s", exc)
            result.deepeval_passed = False
            result.passed = False
            result.error_message = f"DeepEval evaluation failed closed: {type(exc).__name__}"
            return result
