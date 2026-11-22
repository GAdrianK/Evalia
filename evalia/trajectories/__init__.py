"""Sous-package d'évaluation multi-couches des trajectoires d'agents (Raisonnement, Action, Exécution)."""

from evalia.trajectories.schemas import (
    AgentTrajectory,
    BudgetConstraints,
    ToolCallRecord,
    TrajectoryEvalResult,
    TrajectoryMatchMode,
    ToolArgsMatchMode,
)
from evalia.trajectories.deterministic import (
    AgentEvalsTrajectoryMatcher,
    DeterministicTrajectoryEvaluator,
    check_budget_constraints,
    detect_agent_loops,
    validate_tool_calls_pydantic,
)
from evalia.trajectories.deepeval_adapter import (
    AgentLoopDetectionMetric,
    ArgumentCorrectnessMetric,
    DeepEvalLLMTestCase,
    DeepEvalToolCall,
    DeepEvalTrajectoryAdapter,
    PlanAdherenceMetric,
    PlanQualityMetric,
    StepEfficiencyMetric,
    TaskCompletionMetric,
    ToolCorrectnessMetric,
    convert_to_llm_test_case,
)

__all__ = [
    "AgentTrajectory",
    "BudgetConstraints",
    "ToolCallRecord",
    "TrajectoryEvalResult",
    "TrajectoryMatchMode",
    "ToolArgsMatchMode",
    "AgentEvalsTrajectoryMatcher",
    "DeterministicTrajectoryEvaluator",
    "check_budget_constraints",
    "detect_agent_loops",
    "validate_tool_calls_pydantic",
    "AgentLoopDetectionMetric",
    "ArgumentCorrectnessMetric",
    "DeepEvalLLMTestCase",
    "DeepEvalToolCall",
    "DeepEvalTrajectoryAdapter",
    "PlanAdherenceMetric",
    "PlanQualityMetric",
    "StepEfficiencyMetric",
    "TaskCompletionMetric",
    "ToolCorrectnessMetric",
    "convert_to_llm_test_case",
]
