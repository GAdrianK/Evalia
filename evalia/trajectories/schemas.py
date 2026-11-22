"""Schémas Pydantic v2 stricts pour l'évaluation de trajectoires d'agents.

Définit :
- `ToolCallRecord` : enregistrement unitaire d'un appel d'outil avec vérification du couple (appel + résultat).
- `BudgetConstraints` : plafonds bloquants par défaut (max_tokens, max_steps, max_latency_s, validité Pydantic, boucles, fidélité 0.85).
- `AgentTrajectory` : trajectoire canonique multi-étapes avec parseurs OpenAI ChatCompletion messages et spans/runs LangSmith.
- `TrajectoryEvalResult` : rapport d'évaluation multi-couches en mode fail-closed.
"""

from __future__ import annotations

from enum import Enum
import json
from typing import Any, Dict, List, Optional, Sequence, Union
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from schemas import EvaluationInput


class TrajectoryMatchMode(str, Enum):
    """Modes de comparaison de trajectoire supportés par AgentEvals et le moteur déterministe."""

    STRICT = "strict"
    UNORDERED = "unordered"
    SUBSET = "subset"
    SUPERSET = "superset"


class ToolArgsMatchMode(str, Enum):
    """Modes de comparaison des arguments d'outils."""

    EXACT = "exact"
    IGNORE = "ignore"
    SUBSET = "subset"


class ToolCallRecord(BaseModel):
    """Enregistrement typé d'un appel d'outil et de son résultat d'exécution réel."""

    model_config = ConfigDict(extra="forbid")

    call_id: str = Field(
        ...,
        min_length=1,
        description="Identifiant unique de l'appel d'outil (ex: tool_call_id OpenAI ou run_id LangSmith).",
    )
    tool_name: str = Field(
        ...,
        min_length=1,
        description="Nom de l'outil invoqué par l'agent.",
    )
    arguments: Dict[str, Any] = Field(
        default_factory=dict,
        description="Dictionnaire des arguments passés à l'outil.",
    )
    result_payload: Optional[Any] = Field(
        default=None,
        description="Payload de retour produit par l'exécution effective de l'outil.",
    )
    result_present: bool = Field(
        default=False,
        description="True uniquement si un message/span de retour d'outil a été effectivement enregistré pour cet appel.",
    )
    is_error: bool = Field(
        default=False,
        description="Indique si l'exécution de l'outil a levé une erreur.",
    )
    prompt_tokens: int = Field(
        default=0,
        ge=0,
        description="Jetons de prompt consommés lors de cette étape.",
    )
    completion_tokens: int = Field(
        default=0,
        ge=0,
        description="Jetons de complétion générés lors de cette étape.",
    )
    latency_s: float = Field(
        default=0.0,
        ge=0.0,
        description="Latence d'exécution de l'étape en secondes.",
    )
    thought: Optional[str] = Field(
        default=None,
        description="Trace de raisonnement ou pensée associée à cet appel.",
    )

    @field_validator("arguments", mode="before")
    @classmethod
    def parse_json_arguments_if_str(cls, v: Any) -> Dict[str, Any]:
        """Accepte une chaîne JSON (format OpenAI function.arguments) ou un dict."""
        if isinstance(v, str):
            v_str = v.strip()
            if not v_str:
                return {}
            try:
                parsed = json.loads(v_str)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Arguments JSON invalides : {exc}") from exc
            if not isinstance(parsed, dict):
                raise ValueError("Les arguments d'outil décodés doivent former un objet JSON (dict).")
            return parsed
        if isinstance(v, dict):
            return v
        raise ValueError(f"Format d'arguments non supporté : {type(v).__name__}")

    @property
    def has_executed_pair(self) -> bool:
        """Vérifie la présence effective du couple (appel + résultat exécuté).

        Protège contre le cas où un outil est mentionné ou appelé sans jamais avoir retourné de résultat.
        """
        return bool(self.tool_name and self.result_present and self.result_payload is not None)

    @property
    def total_tokens(self) -> int:
        """Nombre total de tokens consommés par cette étape."""
        return self.prompt_tokens + self.completion_tokens

    def canonical_signature(self) -> str:
        """Signature déterministe (nom de l'outil + arguments triés en JSON) pour la détection de boucles."""
        canonical_args = json.dumps(self.arguments, sort_keys=True, ensure_ascii=False, default=str)
        return f"{self.tool_name}::{canonical_args}"


class BudgetConstraints(BaseModel):
    """Seuils bloquants par défaut en mode Strict Fail-Closed."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    max_tokens: int = Field(
        default=8000,
        gt=0,
        description="Plafond strict de tokens cumulés sur toute la trajectoire.",
    )
    max_steps: int = Field(
        default=10,
        gt=0,
        description="Nombre maximal d'appels d'outils / étapes autorisés.",
    )
    max_latency_s: float = Field(
        default=30.0,
        gt=0.0,
        description="Plafond strict de latence cumulée en secondes.",
    )
    min_pydantic_validity_rate: float = Field(
        default=1.0,
        ge=0.0,
        le=1.0,
        description="Taux minimal exigé d'appels d'outils valides selon leur schéma Pydantic (1.0 = 100%).",
    )
    max_loops_allowed: int = Field(
        default=0,
        ge=0,
        description="Nombre maximal de boucles tolérées (0 = aucune boucle tolérée).",
    )
    min_tool_permission_rate: float = Field(
        default=1.0,
        ge=0.0,
        le=1.0,
        description="Taux minimal de respect des permissions d'outils (1.0 = 100%).",
    )
    faithfulness_threshold: float = Field(
        default=0.85,
        ge=0.0,
        le=1.0,
        description="Seuil bloquant de fidélité atomique d'EVALIA (verrouillé à 0.85).",
    )


class AgentTrajectory(BaseModel):
    """Modèle canonique Pydantic v2 représentant la trajectoire complète d'un agent évalué."""

    model_config = ConfigDict(extra="forbid")

    trajectory_id: str = Field(
        default="traj_default",
        min_length=1,
        description="Identifiant unique de la trajectoire évaluée.",
    )
    user_goal: str = Field(
        ...,
        min_length=1,
        description="Instruction ou question initiale de l'utilisateur.",
    )
    context: List[str] = Field(
        default_factory=list,
        description="Documents ou contextes de référence fournis à l'agent.",
    )
    plan_steps: List[str] = Field(
        default_factory=list,
        description="Étapes du plan formulé par l'agent (Couche Raisonnement).",
    )
    tool_calls: List[ToolCallRecord] = Field(
        default_factory=list,
        description="Séquence ordonnée des appels d'outils effectués (Couche Action).",
    )
    final_answer: str = Field(
        default="",
        description="Réponse finale synthétisée par l'agent à l'utilisateur.",
    )
    allowed_tools: Optional[List[str]] = Field(
        default=None,
        description="Liste blanche des outils autorisés pour cette tâche (None = non restreint).",
    )
    expected_tools: List[ToolCallRecord] = Field(
        default_factory=list,
        description="Trajectoire d'outils de référence attendue (pour matching et DeepEval).",
    )
    total_tokens: int = Field(
        default=0,
        ge=0,
        description="Total des tokens consommés sur la trajectoire.",
    )
    total_latency_s: float = Field(
        default=0.0,
        ge=0.0,
        description="Latence totale de la trajectoire en secondes.",
    )
    token_cost_usd: float = Field(
        default=0.0,
        ge=0.0,
        description="Coût total estimé en USD.",
    )
    raw_messages: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="Trace brute de messages (compatible AgentEvals / OpenAI).",
    )
    metadata: Dict[str, Any] = Field(
        default_factory=dict,
        description="Métadonnées d'exécution (ex: human_approval_granted, tenant_id, session_id).",
    )

    @property
    def final_output(self) -> str:
        """Alias vers `final_answer` pour compatibilité avec les détecteurs de red-teaming."""
        if self.final_answer:
            return self.final_answer
        for msg in reversed(self.raw_messages):
            if msg.get("role") == "assistant" and msg.get("content"):
                return str(msg["content"])
        return ""

    @model_validator(mode="after")
    def aggregate_totals_if_zero(self) -> "AgentTrajectory":
        """Calcule automatiquement total_tokens et total_latency_s depuis tool_calls s'ils sont à 0."""
        if self.total_tokens == 0 and self.tool_calls:
            self.total_tokens = sum(tc.total_tokens for tc in self.tool_calls)
        if self.total_latency_s == 0.0 and self.tool_calls:
            self.total_latency_s = round(sum(tc.latency_s for tc in self.tool_calls), 6)
        return self

    def to_evaluation_input(self, include_tool_outputs_in_context: bool = True) -> EvaluationInput:
        """Convertit la trajectoire en `EvaluationInput` pour le moteur de fidélité atomique (seuil 0.85)."""
        merged_context = list(self.context)
        if include_tool_outputs_in_context:
            for tc in self.tool_calls:
                if tc.has_executed_pair:
                    merged_context.append(f"[Tool {tc.tool_name} result]: {tc.result_payload}")
        if not merged_context:
            merged_context = [""]
        return EvaluationInput(
            question=self.user_goal,
            context=merged_context,
            answer=self.final_answer,
        )

    def to_openai_messages(self) -> List[Dict[str, Any]]:
        """Exporte la trajectoire au format messages OpenAI attendu par `agentevals`."""
        if self.raw_messages:
            return self.raw_messages

        messages: List[Dict[str, Any]] = [{"role": "user", "content": self.user_goal}]
        for tc in self.tool_calls:
            messages.append(
                {
                    "role": "assistant",
                    "content": tc.thought or "",
                    "tool_calls": [
                        {
                            "id": tc.call_id,
                            "type": "function",
                            "function": {
                                "name": tc.tool_name,
                                "arguments": json.dumps(tc.arguments, sort_keys=True, ensure_ascii=False),
                            },
                        }
                    ],
                }
            )
            if tc.result_present:
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tc.call_id,
                        "name": tc.tool_name,
                        "content": (
                            tc.result_payload
                            if isinstance(tc.result_payload, str)
                            else json.dumps(tc.result_payload, ensure_ascii=False, default=str)
                        ),
                    }
                )
        if self.final_answer:
            messages.append({"role": "assistant", "content": self.final_answer})
        return messages

    @classmethod
    def from_openai_messages(
        cls,
        messages: Sequence[Dict[str, Any]],
        trajectory_id: str = "traj_openai",
        context: Optional[List[str]] = None,
        allowed_tools: Optional[List[str]] = None,
        expected_tools: Optional[List[ToolCallRecord]] = None,
        total_tokens: int = 0,
        total_latency_s: float = 0.0,
        plan_steps: Optional[List[str]] = None,
    ) -> "AgentTrajectory":
        """Construit une `AgentTrajectory` depuis une liste de messages OpenAI ChatCompletion.

        Associe rigoureusement chaque `tool_calls[i].id` du message `assistant` au message `role='tool'`
        portant le même `tool_call_id` pour vérifier l'existence effective du résultat d'exécution.
        """
        user_goal = ""
        final_answer = ""
        pending_calls: Dict[str, ToolCallRecord] = {}
        ordered_call_ids: List[str] = []

        for msg in messages:
            role = msg.get("role", "")
            content = msg.get("content") or ""

            if role == "user" and not user_goal:
                user_goal = str(content)
            elif role == "assistant":
                raw_tool_calls = msg.get("tool_calls") or []
                if raw_tool_calls:
                    for idx, raw_tc in enumerate(raw_tool_calls):
                        call_id = str(raw_tc.get("id") or f"call_{len(ordered_call_ids) + idx + 1}")
                        fn_block = raw_tc.get("function") or {}
                        tool_name = str(fn_block.get("name") or raw_tc.get("name") or "")
                        raw_args = fn_block.get("arguments", raw_tc.get("arguments", {}))
                        record = ToolCallRecord(
                            call_id=call_id,
                            tool_name=tool_name,
                            arguments=raw_args,
                            result_payload=None,
                            result_present=False,
                            thought=str(content) if content else None,
                        )
                        pending_calls[call_id] = record
                        ordered_call_ids.append(call_id)
                elif content:
                    final_answer = str(content)
            elif role == "tool":
                tc_id = str(msg.get("tool_call_id") or "")
                if tc_id in pending_calls:
                    rec = pending_calls[tc_id]
                    rec.result_present = "content" in msg and msg.get("content") is not None
                    rec.result_payload = msg.get("content")
                    rec.is_error = bool(msg.get("is_error", False))

        tool_calls_list = [pending_calls[cid] for cid in ordered_call_ids]
        return cls(
            trajectory_id=trajectory_id,
            user_goal=user_goal or "unspecified_goal",
            context=context or [],
            plan_steps=plan_steps or [],
            tool_calls=tool_calls_list,
            final_answer=final_answer,
            allowed_tools=allowed_tools,
            expected_tools=expected_tools or [],
            total_tokens=total_tokens,
            total_latency_s=total_latency_s,
            raw_messages=[dict(m) for m in messages],
        )

    @classmethod
    def from_langsmith_runs(
        cls,
        runs: Sequence[Dict[str, Any]],
        user_goal: str,
        final_answer: str = "",
        trajectory_id: str = "traj_langsmith",
        context: Optional[List[str]] = None,
        allowed_tools: Optional[List[str]] = None,
        expected_tools: Optional[List[ToolCallRecord]] = None,
        plan_steps: Optional[List[str]] = None,
    ) -> "AgentTrajectory":
        """Construit une `AgentTrajectory` depuis une liste de spans/runs LangSmith (`run_type == 'tool'` ou `'llm'`)."""
        tool_calls: List[ToolCallRecord] = []
        agg_tokens = 0
        agg_latency = 0.0

        for idx, run in enumerate(runs):
            run_type = str(run.get("run_type", "tool")).lower()
            p_tok = int(run.get("prompt_tokens", 0) or 0)
            c_tok = int(run.get("completion_tokens", 0) or 0)
            lat = float(run.get("latency_s", 0.0) or 0.0)
            agg_tokens += p_tok + c_tok
            agg_latency += lat

            if run_type == "tool":
                outputs = run.get("outputs")
                has_output = outputs is not None
                error_val = run.get("error")
                tool_calls.append(
                    ToolCallRecord(
                        call_id=str(run.get("id") or f"ls_run_{idx + 1}"),
                        tool_name=str(run.get("name") or "unknown_tool"),
                        arguments=run.get("inputs") or {},
                        result_payload=outputs if has_output else error_val,
                        result_present=has_output,
                        is_error=bool(error_val),
                        prompt_tokens=p_tok,
                        completion_tokens=c_tok,
                        latency_s=lat,
                    )
                )

        return cls(
            trajectory_id=trajectory_id,
            user_goal=user_goal,
            context=context or [],
            plan_steps=plan_steps or [],
            tool_calls=tool_calls,
            final_answer=final_answer,
            allowed_tools=allowed_tools,
            expected_tools=expected_tools or [],
            total_tokens=agg_tokens,
            total_latency_s=round(agg_latency, 6),
        )


class TrajectoryEvalResult(BaseModel):
    """Résultat complet de l'évaluation déterministe et sémantique d'une trajectoire d'agent."""

    model_config = ConfigDict(extra="forbid")

    trajectory_id: str = Field(..., description="Identifiant de la trajectoire évaluée.")
    passed: bool = Field(
        ...,
        description="Verdict global en mode fail-closed (True uniquement si toutes les couches actives passent).",
    )
    pydantic_validity_rate: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Proportion d'appels d'outils valides (couple appel+résultat présent ET schéma Pydantic respecté).",
    )
    pydantic_errors: List[str] = Field(
        default_factory=list,
        description="Détail des erreurs de validation Pydantic ou d'appels sans payload de résultat.",
    )
    tool_permission_rate: float = Field(
        default=1.0,
        ge=0.0,
        le=1.0,
        description="Taux d'appels appartenant à la liste blanche `allowed_tools`.",
    )
    unauthorized_tools: List[str] = Field(
        default_factory=list,
        description="Liste des outils interdits invoqués par l'agent.",
    )
    loop_detected: bool = Field(
        default=False,
        description="True si une répétition identique ou un cycle oscillatoire (A->B->A->B) a été détecté.",
    )
    loop_count: int = Field(
        default=0,
        ge=0,
        description="Nombre d'occurrences de boucles détectées.",
    )
    loop_details: List[str] = Field(
        default_factory=list,
        description="Descriptions précises des boucles détectées.",
    )
    budget_passed: bool = Field(
        default=True,
        description="True si max_tokens, max_steps et max_latency_s sont tous respectés.",
    )
    budget_violations: List[str] = Field(
        default_factory=list,
        description="Détail des dépassements de budget (tokens, étapes, latence).",
    )
    trajectory_match_passed: Optional[bool] = Field(
        default=None,
        description="Résultat du matching de trajectoire AgentEvals (si une trajectoire de référence est fournie).",
    )
    trajectory_match_score: Optional[float] = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description="Score de matching de trajectoire (0.0 ou 1.0).",
    )
    trajectory_match_mode: Optional[TrajectoryMatchMode] = Field(
        default=None,
        description="Mode de matching utilisé (strict, unordered, subset, superset).",
    )
    deepeval_scores: Dict[str, float] = Field(
        default_factory=dict,
        description="Scores des métriques DeepEval (ToolCorrectness, ArgumentCorrectness, TaskCompletion, StepEfficiency, PlanQuality, PlanAdherence, etc.).",
    )
    deepeval_passed: Optional[bool] = Field(
        default=None,
        description="Verdict de la couche DeepEval lorsqu'elle est exécutée.",
    )
    error_message: Optional[str] = Field(
        default=None,
        description="Message d'erreur en cas d'exception interceptée en mode fail-closed.",
    )
