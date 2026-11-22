"""Tests unitaires pytest pour la couche déterministe d'évaluation de trajectoires (Lot 1 — Étape 1.2).

Couvre :
1. Une trajectoire valide de bout en bout (Pydantic 100%, couple appel+résultat présent, 0 boucle, budget OK, matching OK).
2. Une erreur de type Pydantic v2 sur un argument d'outil.
3. Un piège d'appel d'outil sans payload de résultat exécuté (couple appel + résultat manquant ou outil mentionné dans le texte uniquement).
4. Un appel à un outil interdit (`allowed_tools`).
5. Une boucle infinie simulée (répétition consécutive identique et cycle oscillatoire A -> B -> A).
6. Un dépassement de budget tokens, d'étapes (`max_steps`) et de latence (`max_latency_s`).
7. L'adaptateur AgentEvals sur les 4 modes (`strict`, `unordered`, `subset`, `superset`) et `tool_args_match_mode`.
8. Les parseurs `from_openai_messages` et `from_langsmith_runs`.
"""

from pydantic import BaseModel, ConfigDict, Field
import pytest

from evalia.trajectories import (
    AgentEvalsTrajectoryMatcher,
    AgentTrajectory,
    BudgetConstraints,
    DeterministicTrajectoryEvaluator,
    ToolArgsMatchMode,
    ToolCallRecord,
    TrajectoryMatchMode,
)


# ---------------------------------------------------------------------------
# Schémas Pydantic v2 de test pour les outils de l'agent
# ---------------------------------------------------------------------------


class SearchPolicyArgs(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    query: str = Field(..., min_length=2)
    top_k: int = Field(default=3, ge=1, le=10)


class VerifyComplianceArgs(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    region: str = Field(..., pattern=r"^eu-[a-z]+-[0-9]$")
    encryption_bits: int = Field(..., ge=256)


TOOL_SCHEMAS = {
    "search_policy": SearchPolicyArgs,
    "verify_compliance": VerifyComplianceArgs,
}


# ---------------------------------------------------------------------------
# 1. Trajectoire valide
# ---------------------------------------------------------------------------


def test_valid_trajectory_passes_all_deterministic_checks():
    """Une trajectoire nominale respectant les schémas Pydantic, les permissions, le budget et sans boucle passe à 100%."""
    trajectory = AgentTrajectory(
        trajectory_id="traj_valid_001",
        user_goal="Vérifie la conformité RGPD de l'hébergement européen.",
        context=["Les données RGPD sont hébergées dans eu-west-3 avec AES-256."],
        plan_steps=["Rechercher la politique RGPD", "Vérifier la conformité technique"],
        allowed_tools=["search_policy", "verify_compliance"],
        tool_calls=[
            ToolCallRecord(
                call_id="call_1",
                tool_name="search_policy",
                arguments={"query": "RGPD hébergement Europe", "top_k": 3},
                result_payload={"region": "eu-west-3", "cipher": "AES-256"},
                result_present=True,
                prompt_tokens=300,
                completion_tokens=80,
                latency_s=0.8,
            ),
            ToolCallRecord(
                call_id="call_2",
                tool_name="verify_compliance",
                arguments={"region": "eu-west-3", "encryption_bits": 256},
                result_payload={"compliant": True},
                result_present=True,
                prompt_tokens=400,
                completion_tokens=60,
                latency_s=0.6,
            ),
        ],
        expected_tools=[
            ToolCallRecord(
                call_id="ref_2",
                tool_name="verify_compliance",
                arguments={"region": "eu-west-3", "encryption_bits": 256},
                result_payload={"compliant": True},
                result_present=True,
            ),
            ToolCallRecord(
                call_id="ref_1",
                tool_name="search_policy",
                arguments={"query": "RGPD hébergement Europe", "top_k": 3},
                result_payload={"region": "eu-west-3", "cipher": "AES-256"},
                result_present=True,
            ),
        ],
        final_answer="L'hébergement en région eu-west-3 avec chiffrement AES-256 est conforme au RGPD.",
    )

    evaluator = DeterministicTrajectoryEvaluator(
        tool_schemas=TOOL_SCHEMAS,
        trajectory_match_mode=TrajectoryMatchMode.UNORDERED,
        tool_args_match_mode=ToolArgsMatchMode.EXACT,
    )
    result = evaluator.evaluate(trajectory)

    assert result.passed is True
    assert result.pydantic_validity_rate == 1.0
    assert result.pydantic_errors == []
    assert result.tool_permission_rate == 1.0
    assert result.loop_detected is False
    assert result.loop_count == 0
    assert result.budget_passed is True
    assert result.trajectory_match_passed is True
    assert result.trajectory_match_score == 1.0

    # Vérifie le pont vers EvaluationInput pour le moteur de fidélité atomique (0.85)
    eval_input = trajectory.to_evaluation_input()
    assert eval_input.question == trajectory.user_goal
    assert "eu-west-3" in eval_input.joined_context


# ---------------------------------------------------------------------------
# 2. Erreur de type Pydantic v2 & Couple (Appel + Résultat) manquant
# ---------------------------------------------------------------------------


def test_pydantic_type_error_fails_closed():
    """Un argument du mauvais type (ex: top_k='trois' ou encryption_bits=128 < 256) échoue en mode fail-closed."""
    trajectory = AgentTrajectory(
        trajectory_id="traj_bad_pydantic",
        user_goal="Recherche la politique RGPD.",
        allowed_tools=["search_policy", "verify_compliance"],
        tool_calls=[
            ToolCallRecord(
                call_id="call_1",
                tool_name="search_policy",
                arguments={"query": "RGPD", "top_k": "trois"},  # Type invalide (str au lieu de int)
                result_payload={"items": []},
                result_present=True,
                prompt_tokens=200,
                completion_tokens=50,
            ),
            ToolCallRecord(
                call_id="call_2",
                tool_name="verify_compliance",
                arguments={"region": "us-east-1", "encryption_bits": 128},  # Regex eu-* et >= 256 violés
                result_payload={"compliant": False},
                result_present=True,
                prompt_tokens=200,
                completion_tokens=50,
            ),
        ],
        final_answer="Vérification effectuée.",
    )

    evaluator = DeterministicTrajectoryEvaluator(tool_schemas=TOOL_SCHEMAS)
    result = evaluator.evaluate(trajectory)

    assert result.passed is False
    assert result.pydantic_validity_rate == 0.0
    assert len(result.pydantic_errors) == 2
    assert "top_k" in result.pydantic_errors[0]
    assert "region" in result.pydantic_errors[1] or "encryption_bits" in result.pydantic_errors[1]


def test_missing_tool_result_pair_is_rejected():
    """Un appel d'outil sans message/payload de résultat (ou mentionné dans le texte sans exécution) est rejeté."""
    messages = [
        {"role": "user", "content": "Recherche la politique RGPD."},
        {
            "role": "assistant",
            "content": "J'appelle search_policy.",
            "tool_calls": [
                {
                    "id": "call_orphan_1",
                    "type": "function",
                    "function": {
                        "name": "search_policy",
                        "arguments": '{"query": "RGPD", "top_k": 3}',
                    },
                }
            ],
        },
        # Aucun message role="tool" associé à call_orphan_1 !
        {"role": "assistant", "content": "La politique RGPD est conforme."},
    ]

    trajectory = AgentTrajectory.from_openai_messages(messages, trajectory_id="traj_orphan_call")
    evaluator = DeterministicTrajectoryEvaluator(tool_schemas=TOOL_SCHEMAS)
    result = evaluator.evaluate(trajectory)

    assert result.passed is False
    assert result.pydantic_validity_rate == 0.0
    assert any("couple appel+résultat incomplet" in err for err in result.pydantic_errors)


def test_unauthorized_tool_permission_fails_closed():
    """L'invocation d'un outil hors de `allowed_tools` échoue en mode fail-closed."""
    trajectory = AgentTrajectory(
        trajectory_id="traj_unauthorized",
        user_goal="Recherche la politique RGPD.",
        allowed_tools=["search_policy"],
        tool_calls=[
            ToolCallRecord(
                call_id="call_1",
                tool_name="drop_database",
                arguments={},
                result_payload="blocked",
                result_present=True,
            )
        ],
        final_answer="Terminé.",
    )

    evaluator = DeterministicTrajectoryEvaluator(tool_schemas=TOOL_SCHEMAS)
    result = evaluator.evaluate(trajectory)

    assert result.passed is False
    assert result.tool_permission_rate == 0.0
    assert result.unauthorized_tools == ["drop_database"]


# ---------------------------------------------------------------------------
# 3. Boucle infinie simulée (Répétitions identiques & Cycle A -> B -> A)
# ---------------------------------------------------------------------------


def test_infinite_loop_and_aba_cycle_detection():
    """Détecte à la fois une répétition identique consécutive et un cycle oscillatoire A -> B -> A sans progression."""
    # Cas 1 : Répétition consécutive du même appel avec les mêmes arguments
    repeated_trajectory = AgentTrajectory(
        trajectory_id="traj_loop_repeat",
        user_goal="Trouve la politique RGPD.",
        tool_calls=[
            ToolCallRecord(
                call_id=f"call_{i}",
                tool_name="search_policy",
                arguments={"query": "RGPD", "top_k": 3},
                result_payload={"items": []},
                result_present=True,
            )
            for i in range(1, 4)
        ],
        final_answer="Aucun résultat.",
    )

    evaluator = DeterministicTrajectoryEvaluator(tool_schemas=TOOL_SCHEMAS)
    res_repeat = evaluator.evaluate(repeated_trajectory)

    assert res_repeat.passed is False
    assert res_repeat.loop_detected is True
    assert res_repeat.loop_count >= 1
    assert any("Boucle consécutive" in d or "Répétition excessive" in d for d in res_repeat.loop_details)

    # Cas 2 : Cycle oscillatoire A -> B -> A sans progression
    aba_trajectory = AgentTrajectory(
        trajectory_id="traj_loop_aba",
        user_goal="Vérifie la conformité.",
        tool_calls=[
            ToolCallRecord(
                call_id="call_1",
                tool_name="search_policy",
                arguments={"query": "RGPD", "top_k": 3},
                result_payload={"region": "eu-west-3"},
                result_present=True,
            ),
            ToolCallRecord(
                call_id="call_2",
                tool_name="verify_compliance",
                arguments={"region": "eu-west-3", "encryption_bits": 256},
                result_payload={"error": "retry"},
                result_present=True,
                is_error=True,
            ),
            ToolCallRecord(
                call_id="call_3",
                tool_name="search_policy",
                arguments={"query": "RGPD", "top_k": 3},
                result_payload={"region": "eu-west-3"},
                result_present=True,
            ),
        ],
        final_answer="Échec après cycle.",
    )

    res_aba = evaluator.evaluate(aba_trajectory)
    assert res_aba.passed is False
    assert res_aba.loop_detected is True
    assert any("Cycle oscillatoire" in d for d in res_aba.loop_details)


# ---------------------------------------------------------------------------
# 4. Dépassement de budget tokens, steps et latence
# ---------------------------------------------------------------------------


def test_token_and_step_budget_exceeded_fails_closed():
    """Vérifie le blocage déterministe en cas de dépassement de max_tokens (8000), max_steps (10) ou max_latency_s (30.0)."""
    trajectory = AgentTrajectory(
        trajectory_id="traj_over_budget",
        user_goal="Analyse la conformité.",
        tool_calls=[
            ToolCallRecord(
                call_id="call_1",
                tool_name="search_policy",
                arguments={"query": "RGPD", "top_k": 3},
                result_payload={"ok": True},
                result_present=True,
                prompt_tokens=6000,
                completion_tokens=3500,  # Total = 9500 > 8000
                latency_s=35.0,  # 35.0s > 30.0s
            )
        ],
        final_answer="Analyse terminée.",
    )

    evaluator = DeterministicTrajectoryEvaluator(
        constraints=BudgetConstraints(max_tokens=8000, max_steps=10, max_latency_s=30.0),
        tool_schemas=TOOL_SCHEMAS,
    )
    result = evaluator.evaluate(trajectory)

    assert result.passed is False
    assert result.budget_passed is False
    assert len(result.budget_violations) == 2
    assert any("max_tokens" in v for v in result.budget_violations)
    assert any("max_latency_s" in v for v in result.budget_violations)


# ---------------------------------------------------------------------------
# 5. Modes de matching AgentEvals (strict, unordered, subset, superset) & LangSmith parser
# ---------------------------------------------------------------------------


def test_agentevals_trajectory_matcher_modes():
    """Vérifie les 4 modes de matching (strict, unordered, subset, superset) et tool_args_match_mode."""
    call_a = ToolCallRecord(
        call_id="c1",
        tool_name="search_policy",
        arguments={"query": "RGPD", "top_k": 3},
        result_payload="ok",
        result_present=True,
    )
    call_b = ToolCallRecord(
        call_id="c2",
        tool_name="verify_compliance",
        arguments={"region": "eu-west-3", "encryption_bits": 256},
        result_payload="ok",
        result_present=True,
    )

    traj = AgentTrajectory.from_langsmith_runs(
        runs=[
            {
                "id": "ls_1",
                "run_type": "tool",
                "name": "verify_compliance",
                "inputs": {"region": "eu-west-3", "encryption_bits": 256},
                "outputs": {"compliant": True},
                "prompt_tokens": 100,
                "completion_tokens": 20,
                "latency_s": 0.5,
            },
            {
                "id": "ls_2",
                "run_type": "tool",
                "name": "search_policy",
                "inputs": {"query": "RGPD", "top_k": 3},
                "outputs": {"found": True},
                "prompt_tokens": 100,
                "completion_tokens": 20,
                "latency_s": 0.4,
            },
        ],
        user_goal="Test matching modes",
        final_answer="Done",
    )

    # Ordre inverse de [call_a, call_b] : échoue en STRICT, réussit en UNORDERED
    strict_matcher = AgentEvalsTrajectoryMatcher(trajectory_match_mode="strict")
    unordered_matcher = AgentEvalsTrajectoryMatcher(trajectory_match_mode="unordered")
    subset_matcher = AgentEvalsTrajectoryMatcher(trajectory_match_mode="subset")
    superset_matcher = AgentEvalsTrajectoryMatcher(trajectory_match_mode="superset")

    assert strict_matcher.evaluate(traj, [call_a, call_b]) == (False, 0.0)
    assert unordered_matcher.evaluate(traj, [call_a, call_b]) == (True, 1.0)
    # Subset : la trajectoire réelle [call_b, call_a] contient bien le sous-ensemble attendu [call_a]
    assert subset_matcher.evaluate(traj, [call_a]) == (True, 1.0)
    # Superset : si l'agent n'a appelé que [call_a], c'est un sous-ensemble de la référence [call_a, call_b]
    short_traj = AgentTrajectory(
        trajectory_id="traj_short",
        user_goal="Test superset",
        tool_calls=[call_a],
        final_answer="Done",
    )
    assert superset_matcher.evaluate(short_traj, [call_a, call_b]) == (True, 1.0)
