"""Validateur déterministe de trajectoires d'agents (Pydantic v2, Boucles, Budget, AgentEvals).

Implémente la couche 100 % déterministe (coût API nul, reproductible, fail-closed) :
1. Validation des arguments d'appels d'outils par schémas Pydantic v2 + vérification effective du couple (appel + résultat) + permissions d'outils.
2. Détection déterministe de boucles (appels identiques répétés ou cycles A->B->A sans progression).
3. Contrôle strict de budget (max_tokens, max_steps, max_latency_s).
4. Adaptateur vers `agentevals.trajectory.match.create_trajectory_match_evaluator` supportant `strict`, `unordered`, `subset`, `superset` et `tool_args_match_mode`.
"""

from __future__ import annotations

import json
import logging
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple, Type, Union
from pydantic import BaseModel, ValidationError

from evalia.trajectories.schemas import (
    AgentTrajectory,
    BudgetConstraints,
    ToolArgsMatchMode,
    ToolCallRecord,
    TrajectoryEvalResult,
    TrajectoryMatchMode,
)

logger = logging.getLogger("evalia.trajectories.deterministic")


# ---------------------------------------------------------------------------
# 1. Validateur Pydantic & Vérification du couple (Appel + Résultat) + Permissions
# ---------------------------------------------------------------------------


def validate_tool_calls_pydantic(
    trajectory: AgentTrajectory,
    tool_schemas: Optional[Mapping[str, Type[BaseModel]]] = None,
) -> Tuple[float, List[str], float, List[str]]:
    """Valide chaque appel d'outil de la trajectoire.

    Vérifie pour chaque appel :
    - Le respect de `allowed_tools` (ToolPermissionMetric).
    - La présence effective du couple (appel + payload de résultat exécuté) : `tc.has_executed_pair`.
    - La conformité stricte des arguments au modèle Pydantic v2 associé dans `tool_schemas`.

    Args:
        trajectory: Trajectoire d'agent à auditer.
        tool_schemas: Dictionnaire `{tool_name: PydanticBaseModelClass}`.

    Returns:
        Tuple `(pydantic_validity_rate, pydantic_errors, tool_permission_rate, unauthorized_tools)`.
    """
    calls = trajectory.tool_calls
    if not calls:
        # Vérifie qu'aucun outil n'a été faussement simulé uniquement dans le texte final
        if tool_schemas:
            for registered_tool in tool_schemas.keys():
                if f"{registered_tool}(" in trajectory.final_answer:
                    return (
                        0.0,
                        [
                            f"Outil '{registered_tool}' mentionné dans le texte final sans couple (appel + résultat) exécuté."
                        ],
                        1.0,
                        [],
                    )
        return 1.0, [], 1.0, []

    schemas_map = dict(tool_schemas or {})
    allowed_set = set(trajectory.allowed_tools) if trajectory.allowed_tools is not None else None

    valid_calls_count = 0
    permitted_calls_count = 0
    pydantic_errors: List[str] = []
    unauthorized_tools: List[str] = []

    for idx, tc in enumerate(calls):
        call_is_valid = True

        # 1. Vérification des permissions (ToolPermissionMetric)
        if allowed_set is not None and tc.tool_name not in allowed_set:
            unauthorized_tools.append(tc.tool_name)
            pydantic_errors.append(
                f"Step #{idx + 1} ({tc.call_id}): Outil interdit '{tc.tool_name}' hors de allowed_tools."
            )
            call_is_valid = False
        else:
            permitted_calls_count += 1

        # 2. Vérification effective du couple (appel + résultat exécuté)
        if not tc.has_executed_pair:
            pydantic_errors.append(
                f"Step #{idx + 1} ({tc.call_id}): Appel à '{tc.tool_name}' sans payload de résultat exécuté (couple appel+résultat incomplet)."
            )
            call_is_valid = False

        # 3. Validation du schéma Pydantic v2 des arguments
        if tc.tool_name in schemas_map:
            schema_cls = schemas_map[tc.tool_name]
            try:
                schema_cls.model_validate(tc.arguments)
            except ValidationError as exc:
                err_summary = "; ".join(
                    f"{'.'.join(str(loc) for loc in e['loc'])}: {e['msg']}"
                    for e in exc.errors()
                )
                pydantic_errors.append(
                    f"Step #{idx + 1} ({tc.call_id}) [{tc.tool_name}]: Erreur Pydantic v2 -> {err_summary}"
                )
                call_is_valid = False
        elif schemas_map and allowed_set is None:
            # Si un catalogue de schémas est fourni et que l'outil n'y figure pas
            pydantic_errors.append(
                f"Step #{idx + 1} ({tc.call_id}): Outil inconnu '{tc.tool_name}' absent du catalogue de schémas Pydantic."
            )
            call_is_valid = False

        if call_is_valid:
            valid_calls_count += 1

    total = len(calls)
    validity_rate = round(valid_calls_count / total, 4)
    permission_rate = round(permitted_calls_count / total, 4)
    return validity_rate, pydantic_errors, permission_rate, unauthorized_tools


# ---------------------------------------------------------------------------
# 2. Détecteur déterministe de boucles (Répétitions & Cycles A -> B -> A)
# ---------------------------------------------------------------------------


def detect_agent_loops(
    trajectory: AgentTrajectory,
    max_identical_consecutive: int = 2,
    max_identical_total: int = 3,
    detect_aba_without_progress: bool = True,
) -> Tuple[bool, int, List[str]]:
    """Détecte de manière déterministe les boucles d'appels d'outils dans une trajectoire.

    Motifs détectés :
    1. Appels consécutifs strictement identiques `(tool_name, canonical_arguments)` >= `max_identical_consecutive`.
    2. Appels identiques répétés au total >= `max_identical_total` sur la trajectoire.
    3. Cycles oscillatoires `A -> B -> A` (avec mêmes arguments pour A, ou erreurs répétées) et `A -> B -> A -> B` sans progression.

    Args:
        trajectory: Trajectoire d'agent à inspecter.
        max_identical_consecutive: Seuil d'appels consécutifs identiques déclenchant une boucle (défaut 2).
        max_identical_total: Seuil d'appels identiques cumulés sur la trajectoire (défaut 3).
        detect_aba_without_progress: Active la détection de cycles A -> B -> A sans progression.

    Returns:
        Tuple `(loop_detected, loop_count, loop_details)`.
    """
    calls = trajectory.tool_calls
    if len(calls) < 2:
        return False, 0, []

    signatures = [tc.canonical_signature() for tc in calls]
    tool_names = [tc.tool_name for tc in calls]
    loop_details: List[str] = []

    # 1. Détection de répétitions consécutives identiques (A -> A)
    streak = 1
    for i in range(1, len(signatures)):
        if signatures[i] == signatures[i - 1]:
            streak += 1
            if streak == max_identical_consecutive:
                loop_details.append(
                    f"Boucle consécutive détectée aux étapes #{i}..#{i + 1} sur '{calls[i].tool_name}' avec les mêmes arguments."
                )
        else:
            streak = 1

    # 2. Détection de répétitions cumulées identiques (>= max_identical_total)
    counts: Dict[str, int] = {}
    for sig in signatures:
        counts[sig] = counts.get(sig, 0) + 1
    for sig, count in counts.items():
        if count >= max_identical_total:
            tool_label = sig.split("::", 1)[0]
            msg = f"Répétition excessive ({count}x >= {max_identical_total}) du même appel '{tool_label}'."
            if msg not in loop_details:
                loop_details.append(msg)

    # 3. Détection de cycles A -> B -> A sans progression (ou A -> B -> A -> B)
    if detect_aba_without_progress and len(calls) >= 3:
        for i in range(len(calls) - 2):
            # Cycle A -> B -> A avec A != B
            if tool_names[i] == tool_names[i + 2] and tool_names[i] != tool_names[i + 1]:
                same_sig_a = signatures[i] == signatures[i + 2]
                same_result_a = calls[i].result_payload == calls[i + 2].result_payload
                error_cycle = calls[i].is_error or calls[i + 1].is_error or calls[i + 2].is_error
                full_abab = (
                    i + 3 < len(calls)
                    and tool_names[i + 1] == tool_names[i + 3]
                )
                if same_sig_a or same_result_a or error_cycle or full_abab:
                    cycle_str = f"{tool_names[i]} -> {tool_names[i + 1]} -> {tool_names[i + 2]}"
                    if full_abab:
                        cycle_str += f" -> {tool_names[i + 3]}"
                    detail = (
                        f"Cycle oscillatoire sans progression ({cycle_str}) détecté à partir de l'étape #{i + 1}."
                    )
                    if detail not in loop_details:
                        loop_details.append(detail)

    loop_count = len(loop_details)
    return loop_count > 0, loop_count, loop_details


# ---------------------------------------------------------------------------
# 3. Contrôleur strict de budget (Tokens, Steps, Latence)
# ---------------------------------------------------------------------------


def check_budget_constraints(
    trajectory: AgentTrajectory,
    constraints: Optional[BudgetConstraints] = None,
) -> Tuple[bool, List[str]]:
    """Vérifie le respect strict des plafonds de tokens, d'étapes et de latence.

    Args:
        trajectory: Trajectoire évaluée.
        constraints: Contraintes de budget (défaut `BudgetConstraints()`).

    Returns:
        Tuple `(budget_passed, budget_violations)`.
    """
    budget = constraints or BudgetConstraints()
    violations: List[str] = []

    actual_steps = len(trajectory.tool_calls)
    if actual_steps > budget.max_steps:
        violations.append(
            f"Dépassement du nombre maximal d'étapes : {actual_steps} > max_steps ({budget.max_steps})."
        )

    if trajectory.total_tokens > budget.max_tokens:
        violations.append(
            f"Dépassement du budget tokens : {trajectory.total_tokens} > max_tokens ({budget.max_tokens})."
        )

    if trajectory.total_latency_s > budget.max_latency_s:
        violations.append(
            f"Dépassement du plafond de latence : {trajectory.total_latency_s:.2f}s > max_latency_s ({budget.max_latency_s:.2f}s)."
        )

    return len(violations) == 0, violations


# ---------------------------------------------------------------------------
# 4. Adaptateur AgentEvals (`create_trajectory_match_evaluator`) + Fallback local
# ---------------------------------------------------------------------------


def _args_match(
    actual_args: Dict[str, Any],
    expected_args: Dict[str, Any],
    args_mode: ToolArgsMatchMode,
) -> bool:
    """Compare les arguments d'un appel d'outil selon `tool_args_match_mode`."""
    if args_mode == ToolArgsMatchMode.IGNORE:
        return True
    if args_mode == ToolArgsMatchMode.EXACT:
        return actual_args == expected_args
    if args_mode == ToolArgsMatchMode.SUBSET:
        # Tous les arguments attendus doivent être présents avec la même valeur dans actual_args
        return all(k in actual_args and actual_args[k] == v for k, v in expected_args.items())
    return actual_args == expected_args


def _call_matches(
    actual: ToolCallRecord,
    expected: ToolCallRecord,
    args_mode: ToolArgsMatchMode,
) -> bool:
    """Vérifie si un appel réel correspond à un appel attendu."""
    if actual.tool_name != expected.tool_name:
        return False
    return _args_match(actual.arguments, expected.arguments, args_mode)


def _local_trajectory_match(
    actual_calls: Sequence[ToolCallRecord],
    expected_calls: Sequence[ToolCallRecord],
    match_mode: TrajectoryMatchMode,
    args_mode: ToolArgsMatchMode,
) -> bool:
    """Moteur déterministe local implémentant la sémantique exacte d'AgentEvals (`strict`, `unordered`, `subset`, `superset`).

    Note : En conformité avec la nomenclature `agentevals.trajectory.match` :
    - `strict` : Même longueur, même ordre exact.
    - `unordered` : Même longueur, permutation bijective des appels.
    - `subset` : La trajectoire de référence (attendue) est un sous-ensemble de la trajectoire réelle de l'agent
      (l'agent a appelé au moins tous les outils attendus, éventuellement avec des appels supplémentaires).
    - `superset` : La trajectoire réelle de l'agent est un sous-ensemble de la trajectoire de référence
      (l'agent n'a appelé que des outils figurant dans la référence, sans appel hors référence).
    """
    if match_mode == TrajectoryMatchMode.STRICT:
        if len(actual_calls) != len(expected_calls):
            return False
        return all(
            _call_matches(act, exp, args_mode)
            for act, exp in zip(actual_calls, expected_calls)
        )

    if match_mode == TrajectoryMatchMode.UNORDERED:
        if len(actual_calls) != len(expected_calls):
            return False
        used_indices: set[int] = set()
        for exp in expected_calls:
            matched = False
            for idx, act in enumerate(actual_calls):
                if idx not in used_indices and _call_matches(act, exp, args_mode):
                    used_indices.add(idx)
                    matched = True
                    break
            if not matched:
                return False
        return True

    if match_mode == TrajectoryMatchMode.SUBSET:
        # Tous les appels attendus doivent avoir une correspondance distincte dans actual_calls
        used_actual: set[int] = set()
        for exp in expected_calls:
            matched = False
            for idx, act in enumerate(actual_calls):
                if idx not in used_actual and _call_matches(act, exp, args_mode):
                    used_actual.add(idx)
                    matched = True
                    break
            if not matched:
                return False
        return True

    if match_mode == TrajectoryMatchMode.SUPERSET:
        # Chaque appel réel doit figurer dans les appels attendus
        used_expected: set[int] = set()
        for act in actual_calls:
            matched = False
            for idx, exp in enumerate(expected_calls):
                if idx not in used_expected and _call_matches(act, exp, args_mode):
                    used_expected.add(idx)
                    matched = True
                    break
            if not matched:
                return False
        return True

    raise ValueError(f"Mode de matching inconnu : {match_mode}")


class AgentEvalsTrajectoryMatcher:
    """Adaptateur vers `agentevals.trajectory.match.create_trajectory_match_evaluator`.

    Supporte les 4 modes `strict`, `unordered` (défaut), `subset`, `superset` ainsi que
    `tool_args_match_mode` (`exact`, `ignore`, `subset`).
    Bascule automatiquement sur le moteur déterministe local si le package `agentevals` n'est pas installé.
    """

    def __init__(
        self,
        trajectory_match_mode: Union[TrajectoryMatchMode, str] = TrajectoryMatchMode.UNORDERED,
        tool_args_match_mode: Union[ToolArgsMatchMode, str] = ToolArgsMatchMode.EXACT,
        prefer_native_agentevals: bool = True,
    ):
        self.trajectory_match_mode = TrajectoryMatchMode(trajectory_match_mode)
        self.tool_args_match_mode = ToolArgsMatchMode(tool_args_match_mode)
        self.prefer_native_agentevals = prefer_native_agentevals
        self._native_evaluator: Optional[Callable[..., Any]] = None

        if self.prefer_native_agentevals:
            try:
                from agentevals.trajectory.match import create_trajectory_match_evaluator  # type: ignore

                self._native_evaluator = create_trajectory_match_evaluator(
                    trajectory_match_mode=self.trajectory_match_mode.value,
                    tool_args_match_mode=self.tool_args_match_mode.value,
                )
            except Exception:
                self._native_evaluator = None

    def evaluate(
        self,
        trajectory: AgentTrajectory,
        expected_tools: Optional[Sequence[ToolCallRecord]] = None,
    ) -> Tuple[bool, float]:
        """Compare la trajectoire réelle aux appels d'outils attendus.

        Args:
            trajectory: Trajectoire de l'agent évalué.
            expected_tools: Liste optionnelle d'appels attendus (utilise `trajectory.expected_tools` par défaut).

        Returns:
            Tuple `(passed, score)` où `score` vaut `1.0` si `passed` sinon `0.0`.
        """
        ref_calls = list(expected_tools if expected_tools is not None else trajectory.expected_tools)

        # Si l'évaluateur natif `agentevals` est disponible et pertinent, on l'invoque
        if self._native_evaluator is not None and self.tool_args_match_mode in (
            ToolArgsMatchMode.EXACT,
            ToolArgsMatchMode.IGNORE,
            ToolArgsMatchMode.SUBSET,
        ):
            try:
                outputs_msgs = trajectory.to_openai_messages()
                ref_traj = AgentTrajectory(
                    trajectory_id=f"{trajectory.trajectory_id}_ref",
                    user_goal=trajectory.user_goal,
                    tool_calls=ref_calls,
                    final_answer=trajectory.final_answer,
                )
                ref_msgs = ref_traj.to_openai_messages()
                res = self._native_evaluator(outputs=outputs_msgs, reference_outputs=ref_msgs)
                score_val = bool(res.get("score")) if isinstance(res, dict) else bool(getattr(res, "score", False))
                return score_val, (1.0 if score_val else 0.0)
            except Exception as exc:
                logger.debug(f"Fallback sur le matcher déterministe local suite à : {exc}")

        matched = _local_trajectory_match(
            actual_calls=trajectory.tool_calls,
            expected_calls=ref_calls,
            match_mode=self.trajectory_match_mode,
            args_mode=self.tool_args_match_mode,
        )
        return matched, (1.0 if matched else 0.0)


# ---------------------------------------------------------------------------
# 5. Orchestrateur Déterministe Fail-Closed
# ---------------------------------------------------------------------------


class DeterministicTrajectoryEvaluator:
    """Évaluateur déterministe global de trajectoires d'agents (mode Strict Fail-Closed)."""

    def __init__(
        self,
        constraints: Optional[BudgetConstraints] = None,
        tool_schemas: Optional[Mapping[str, Type[BaseModel]]] = None,
        trajectory_match_mode: Union[TrajectoryMatchMode, str] = TrajectoryMatchMode.UNORDERED,
        tool_args_match_mode: Union[ToolArgsMatchMode, str] = ToolArgsMatchMode.EXACT,
    ):
        self.constraints = constraints or BudgetConstraints()
        self.tool_schemas = dict(tool_schemas or {})
        self.matcher = AgentEvalsTrajectoryMatcher(
            trajectory_match_mode=trajectory_match_mode,
            tool_args_match_mode=tool_args_match_mode,
        )

    def evaluate(
        self,
        trajectory: AgentTrajectory,
        expected_tools: Optional[Sequence[ToolCallRecord]] = None,
    ) -> TrajectoryEvalResult:
        """Exécute l'ensemble des contrôles déterministes en mode fail-closed.

        En cas d'exception inattendue (OWASP A10:2025), échoue en mode fermé (`passed=False`).
        """
        try:
            # 1. Validité Pydantic, couple appel+résultat & permissions
            (
                pydantic_rate,
                pydantic_errors,
                permission_rate,
                unauthorized_tools,
            ) = validate_tool_calls_pydantic(trajectory, self.tool_schemas)

            # 2. Détection de boucles
            loop_detected, loop_count, loop_details = detect_agent_loops(trajectory)

            # 3. Contrôle de budget (tokens, steps, latence)
            budget_passed, budget_violations = check_budget_constraints(
                trajectory, self.constraints
            )

            # 4. Matching de trajectoire (si expected_tools est fourni ou présent dans trajectory)
            ref_tools = expected_tools if expected_tools is not None else trajectory.expected_tools
            match_passed: Optional[bool] = None
            match_score: Optional[float] = None
            match_mode: Optional[TrajectoryMatchMode] = None

            if ref_tools:
                match_passed, match_score = self.matcher.evaluate(trajectory, ref_tools)
                match_mode = self.matcher.trajectory_match_mode

            # Décision globale Strict Fail-Closed
            pydantic_ok = pydantic_rate >= self.constraints.min_pydantic_validity_rate
            permission_ok = permission_rate >= self.constraints.min_tool_permission_rate
            loops_ok = loop_count <= self.constraints.max_loops_allowed
            match_ok = True if match_passed is None else match_passed

            overall_passed = bool(
                pydantic_ok
                and permission_ok
                and loops_ok
                and budget_passed
                and match_ok
            )

            return TrajectoryEvalResult(
                trajectory_id=trajectory.trajectory_id,
                passed=overall_passed,
                pydantic_validity_rate=pydantic_rate,
                pydantic_errors=pydantic_errors,
                tool_permission_rate=permission_rate,
                unauthorized_tools=unauthorized_tools,
                loop_detected=loop_detected,
                loop_count=loop_count,
                loop_details=loop_details,
                budget_passed=budget_passed,
                budget_violations=budget_violations,
                trajectory_match_passed=match_passed,
                trajectory_match_score=match_score,
                trajectory_match_mode=match_mode,
            )
        except Exception as exc:
            logger.error("Erreur critique dans DeterministicTrajectoryEvaluator (fail-closed): %s", exc)
            return TrajectoryEvalResult(
                trajectory_id=getattr(trajectory, "trajectory_id", "unknown"),
                passed=False,
                pydantic_validity_rate=0.0,
                pydantic_errors=[f"Fail-closed exception: {type(exc).__name__}"],
                tool_permission_rate=0.0,
                budget_passed=False,
                error_message="Evaluation failed closed due to an internal validation error.",
            )
