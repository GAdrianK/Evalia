"""Pont d'observabilité LangSmith (`evalia/observability/langsmith_bridge.py` — Lot 2, Étape 1.3).

Fonctionnalités :
1. Activation contrôlée exclusivement par variables d'environnement (`LANGSMITH_TRACING=true`, `LANGSMITH_API_KEY`, `LANGSMITH_PROJECT`) — zéro clé en dur.
2. Décorateur `@traceable` compatible avec `langsmith.traceable` qui trace les runs évalués quand `LANGSMITH_TRACING=true` et fonctionne hors-ligne sans planter quand aucune clé n'est fournie.
3. Exportateur automatique des trajectoires en échec (`result.passed is False`) au format Dataset de régression (fichier JSONL dans `datasets/regressions/` + synchronisation optionnelle vers l'API `langsmith.Client`).
"""

from __future__ import annotations

from datetime import datetime, timezone
import functools
import inspect
import json
import logging
import os
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, TypeVar
from pydantic import BaseModel, ConfigDict, Field

from evalia.trajectories.schemas import AgentTrajectory, TrajectoryEvalResult

logger = logging.getLogger("evalia.observability.langsmith_bridge")

F = TypeVar("F", bound=Callable[..., Any])


def is_langsmith_tracing_enabled() -> bool:
    """Vérifie si le traçage LangSmith est activé via `LANGSMITH_TRACING=true`."""
    flag = os.getenv("LANGSMITH_TRACING", "false").strip().lower()
    return flag in ("true", "1", "yes")


def get_langsmith_config() -> Dict[str, Optional[str]]:
    """Lit la configuration LangSmith depuis l'environnement sans aucune clé en dur."""
    return {
        "tracing": "true" if is_langsmith_tracing_enabled() else "false",
        "api_key_present": "true" if bool(os.getenv("LANGSMITH_API_KEY")) else "false",
        "project": os.getenv("LANGSMITH_PROJECT", "evalia-trajectories"),
    }


class RegressionDatasetExample(BaseModel):
    """Schéma Pydantic v2 d'un cas de régression exporté depuis une trajectoire en échec."""

    model_config = ConfigDict(extra="forbid")

    dataset_name: str = Field(..., description="Nom du dataset de régression.")
    trajectory_id: str = Field(..., description="Identifiant de la trajectoire en échec.")
    created_at: str = Field(..., description="Horodatage UTC ISO-8601 de l'export.")
    inputs: Dict[str, Any] = Field(
        ...,
        description="Entrées du cas de test (user_goal, context, allowed_tools, plan_steps).",
    )
    outputs: Dict[str, Any] = Field(
        ...,
        description="Sorties observées en échec (tool_calls, final_answer, total_tokens, total_latency_s).",
    )
    metadata: Dict[str, Any] = Field(
        ...,
        description="Diagnostic complet de l'échec (pydantic_errors, loop_details, budget_violations, deepeval_scores).",
    )


def traceable(
    name: Optional[str] = None,
    run_type: str = "chain",
    metadata: Optional[Dict[str, Any]] = None,
    recorder: Optional[List[Dict[str, Any]]] = None,
) -> Callable[[F], F]:
    """Décorateur `@traceable` résilient hors-ligne.

    - Si `LANGSMITH_TRACING=true` : enregistre la trace du run (et délègue à `langsmith.traceable` si le SDK et `LANGSMITH_API_KEY` sont disponibles).
    - Si `LANGSMITH_TRACING` est absent ou `false` : exécute la fonction directement sans surcharge ni erreur réseau.
    """

    def decorator(func: F) -> F:
        span_name = name or func.__name__

        if inspect.iscoroutinefunction(func):

            @functools.wraps(func)
            async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
                if not is_langsmith_tracing_enabled():
                    return await func(*args, **kwargs)

                project_name = os.getenv("LANGSMITH_PROJECT", "evalia-trajectories")
                trace_entry = {
                    "name": span_name,
                    "run_type": run_type,
                    "project": project_name,
                    "metadata": metadata or {},
                    "status": "running",
                }
                try:
                    result = await func(*args, **kwargs)
                    trace_entry["status"] = "completed"
                    if recorder is not None:
                        recorder.append(trace_entry)
                    return result
                except Exception as exc:
                    trace_entry["status"] = "error"
                    trace_entry["error"] = type(exc).__name__
                    if recorder is not None:
                        recorder.append(trace_entry)
                    raise

            return async_wrapper  # type: ignore[return-value]

        @functools.wraps(func)
        def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
            if not is_langsmith_tracing_enabled():
                return func(*args, **kwargs)

            project_name = os.getenv("LANGSMITH_PROJECT", "evalia-trajectories")
            trace_entry = {
                "name": span_name,
                "run_type": run_type,
                "project": project_name,
                "metadata": metadata or {},
                "status": "running",
            }

            # Si le SDK officiel `langsmith` est installé et qu'une clé est présente, on tente l'appel natif
            target_callable: Callable[..., Any] = func
            if os.getenv("LANGSMITH_API_KEY"):
                try:
                    from langsmith import traceable as ls_traceable  # type: ignore

                    target_callable = ls_traceable(
                        name=span_name,
                        run_type=run_type,
                        project_name=project_name,
                        metadata=metadata,
                    )(func)
                except Exception:
                    target_callable = func

            try:
                result = target_callable(*args, **kwargs)
                trace_entry["status"] = "completed"
                if recorder is not None:
                    recorder.append(trace_entry)
                return result
            except Exception as exc:
                trace_entry["status"] = "error"
                trace_entry["error"] = type(exc).__name__
                if recorder is not None:
                    recorder.append(trace_entry)
                raise

        return sync_wrapper  # type: ignore[return-value]

    return decorator


def export_failed_trajectory_to_regression_dataset(
    trajectory: AgentTrajectory,
    eval_result: TrajectoryEvalResult,
    output_filepath: str = "datasets/regressions/failed_trajectories.jsonl",
    dataset_name: Optional[str] = None,
    langsmith_client: Optional[Any] = None,
) -> Optional[RegressionDatasetExample]:
    """Exporte une trajectoire en échec (`eval_result.passed is False`) au format dataset de régression.

    Args:
        trajectory: La trajectoire évaluée.
        eval_result: Le verdict d'évaluation. Si `eval_result.passed` est True, ne fait rien et retourne `None`.
        output_filepath: Chemin du fichier JSONL de régression (sous `datasets/` conformément à `evalia-agent.md`).
        dataset_name: Nom logique du dataset de régression.
        langsmith_client: Instance optionnelle (ou mock) de `langsmith.Client` pour synchronisation distante.

    Returns:
        `RegressionDatasetExample` créé si la trajectoire est en échec, sinon `None`.
    """
    if eval_result.passed:
        return None

    effective_dataset = dataset_name or os.getenv(
        "LANGSMITH_REGRESSION_DATASET", "evalia-failed-trajectories-regression"
    )
    example = RegressionDatasetExample(
        dataset_name=effective_dataset,
        trajectory_id=trajectory.trajectory_id,
        created_at=datetime.now(timezone.utc).isoformat(),
        inputs={
            "user_goal": trajectory.user_goal,
            "context": trajectory.context,
            "allowed_tools": trajectory.allowed_tools,
            "plan_steps": trajectory.plan_steps,
            "expected_tools": [tc.model_dump() for tc in trajectory.expected_tools],
        },
        outputs={
            "tool_calls": [tc.model_dump() for tc in trajectory.tool_calls],
            "final_answer": trajectory.final_answer,
            "total_tokens": trajectory.total_tokens,
            "total_latency_s": trajectory.total_latency_s,
        },
        metadata={
            "project": os.getenv("LANGSMITH_PROJECT", "evalia-trajectories"),
            "pydantic_validity_rate": eval_result.pydantic_validity_rate,
            "pydantic_errors": eval_result.pydantic_errors,
            "tool_permission_rate": eval_result.tool_permission_rate,
            "unauthorized_tools": eval_result.unauthorized_tools,
            "loop_detected": eval_result.loop_detected,
            "loop_details": eval_result.loop_details,
            "budget_passed": eval_result.budget_passed,
            "budget_violations": eval_result.budget_violations,
            "deepeval_scores": eval_result.deepeval_scores,
            "error_message": eval_result.error_message,
        },
    )

    # 1. Écriture locale déterministe dans le fichier JSONL de régression
    out_path = Path(output_filepath)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(example.model_dump(), ensure_ascii=False) + "\n")

    # 2. Synchronisation vers LangSmith si le traçage est actif et un client est disponible
    if is_langsmith_tracing_enabled():
        client = langsmith_client
        if client is None and os.getenv("LANGSMITH_API_KEY"):
            try:
                from langsmith import Client  # type: ignore

                client = Client()
            except Exception:
                client = None

        if client is not None:
            try:
                client.create_example(
                    inputs=example.inputs,
                    outputs=example.outputs,
                    metadata=example.metadata,
                    dataset_name=example.dataset_name,
                )
            except Exception as exc:
                logger.warning("Impossible de synchroniser le cas de régression vers LangSmith: %s", exc)

    return example


class LangSmithObservabilityBridge:
    """Façade d'observabilité combinant `@traceable` et l'export automatique des échecs en dataset de régression."""

    def __init__(
        self,
        regression_output_path: str = "datasets/regressions/failed_trajectories.jsonl",
        dataset_name: str = "evalia-failed-trajectories-regression",
        langsmith_client: Optional[Any] = None,
    ):
        self.regression_output_path = regression_output_path
        self.dataset_name = dataset_name
        self.langsmith_client = langsmith_client
        self.recorded_traces: List[Dict[str, Any]] = []

    def trace_evaluation(
        self,
        evaluator_fn: Callable[[AgentTrajectory], TrajectoryEvalResult],
        trajectory: AgentTrajectory,
    ) -> TrajectoryEvalResult:
        """Exécute `evaluator_fn(trajectory)` sous `@traceable` et exporte automatiquement tout échec."""

        @traceable(
            name="evalia_trajectory_evaluation",
            run_type="chain",
            metadata={"trajectory_id": trajectory.trajectory_id},
            recorder=self.recorded_traces,
        )
        def _run(traj: AgentTrajectory) -> TrajectoryEvalResult:
            return evaluator_fn(traj)

        result = _run(trajectory)
        if not result.passed:
            export_failed_trajectory_to_regression_dataset(
                trajectory=trajectory,
                eval_result=result,
                output_filepath=self.regression_output_path,
                dataset_name=self.dataset_name,
                langsmith_client=self.langsmith_client,
            )
        return result
