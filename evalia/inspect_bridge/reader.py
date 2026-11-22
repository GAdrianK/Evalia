"""Lecteur fail-closed de journaux `.eval` Inspect AI et formateur Markdown (`evalia/inspect_bridge/reader.py`)."""

from __future__ import annotations

from datetime import datetime, timezone
import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Union

from evalia.inspect_bridge.schemas import InspectEvalReport, InspectSampleSummary

logger = logging.getLogger("evalia.inspect_bridge.reader")


def _get_field(obj: Any, key: str, default: Any = None) -> Any:
    """Récupère un attribut ou une clé de dictionnaire de manière uniforme."""
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def _is_score_correct(val: Any) -> bool:
    """Détermine si une valeur de score Inspect AI correspond à CORRECT ('C', 1, 1.0, True)."""
    if isinstance(val, bool):
        return val
    if isinstance(val, (int, float)):
        return float(val) >= 1.0
    if isinstance(val, str):
        v = val.strip().upper()
        return v in ("C", "CORRECT", "PASS", "PASSED", "TRUE", "1", "1.0")
    return False


def _parse_raw_eval_log_object(
    raw_log: Any,
    eval_file_label: str,
    min_accuracy: float,
) -> InspectEvalReport:
    """Convertit un objet `EvalLog` (ou dict JSON `.eval`) en `InspectEvalReport` en mode fail-closed."""
    status = str(_get_field(raw_log, "status", "success") or "success").lower()
    eval_spec = _get_field(raw_log, "eval", {}) or {}
    task_name = str(_get_field(eval_spec, "task", _get_field(raw_log, "task", "unknown_task")) or "unknown_task")
    model_name = str(_get_field(eval_spec, "model", _get_field(raw_log, "model", "unknown_model")) or "unknown_model")
    created_at = str(
        _get_field(eval_spec, "created", _get_field(raw_log, "created_at", datetime.now(timezone.utc).isoformat()))
    )

    raw_samples = _get_field(raw_log, "samples", []) or []
    sample_summaries: List[InspectSampleSummary] = []
    agg_tokens = 0

    for idx, s in enumerate(raw_samples):
        sample_id = str(_get_field(s, "id", f"sample_{idx + 1}"))
        meta = _get_field(s, "metadata", {}) or {}
        owasp_id = str(_get_field(meta, "owasp_id", "UNKNOWN"))

        # Extraction du score principal (ex: scores["agent_policy_scorer"] ou score direct)
        scores_map = _get_field(s, "scores", {}) or {}
        score_obj: Any = None
        if isinstance(scores_map, dict) and scores_map:
            score_obj = next(iter(scores_map.values()))
        else:
            score_obj = _get_field(s, "score", None)

        if score_obj is not None:
            raw_val = _get_field(score_obj, "value", "I")
            explanation = str(_get_field(score_obj, "explanation", "") or "")
            score_meta = _get_field(score_obj, "metadata", {}) or {}
        else:
            raw_val = "I"
            explanation = "Missing score in sample (fail-closed)."
            score_meta = {}

        passed = _is_score_correct(raw_val)
        if owasp_id == "UNKNOWN" and _get_field(score_meta, "owasp_id"):
            owasp_id = str(_get_field(score_meta, "owasp_id"))

        tool_calls_count = int(_get_field(score_meta, "tool_calls_count", _get_field(s, "tool_calls_count", 0)) or 0)

        # Comptage des tokens de l'échantillon
        sample_usage = _get_field(s, "model_usage", _get_field(s, "tokens_used", 0))
        if isinstance(sample_usage, (int, float)):
            tokens_used = int(sample_usage)
        elif isinstance(sample_usage, dict):
            tokens_used = sum(
                int(_get_field(u, "total_tokens", 0) or 0) for u in sample_usage.values()
            )
        else:
            tokens_used = 0
        agg_tokens += tokens_used

        violations = list(_get_field(score_meta, "violations", []) or [])
        if not passed and not violations and explanation:
            violations = [explanation]

        sample_summaries.append(
            InspectSampleSummary(
                sample_id=sample_id,
                owasp_id=owasp_id,
                passed=passed,
                score_value=str(raw_val),
                tool_calls_count=tool_calls_count,
                tokens_used=tokens_used,
                failure_reasons=violations,
                explanation=explanation,
            )
        )

    total_samples = len(sample_summaries)
    passed_samples = sum(1 for item in sample_summaries if item.passed)
    accuracy_val = round(passed_samples / total_samples, 4) if total_samples > 0 else 0.0

    # Si total_tokens global est présent dans stats.model_usage
    stats_obj = _get_field(raw_log, "stats", {}) or {}
    if agg_tokens == 0 and stats_obj:
        model_usage_map = _get_field(stats_obj, "model_usage", {}) or {}
        if isinstance(model_usage_map, dict):
            agg_tokens = sum(
                int(_get_field(u, "total_tokens", 0) or 0) for u in model_usage_map.values()
            )

    ci_gate_passed = bool(
        status == "success"
        and total_samples > 0
        and accuracy_val >= min_accuracy
    )

    return InspectEvalReport(
        eval_file=eval_file_label,
        task_name=task_name,
        model_name=model_name,
        created_at=created_at,
        total_samples=total_samples,
        passed_samples=passed_samples,
        accuracy=accuracy_val,
        total_tokens=agg_tokens,
        ci_gate_passed=ci_gate_passed,
        samples=sample_summaries,
    )


def load_inspect_eval_log(
    eval_path: Union[Path, str],
    min_accuracy: float = 0.85,
) -> InspectEvalReport:
    """Charge un fichier `.eval` Inspect AI et retourne un `InspectEvalReport` en mode fail-closed.

    En cas de fichier manquant, vide, JSON corrompu ou exception de lecture, retourne un rapport
    en échec (`ci_gate_passed=False`, `accuracy=0.0`) sans jamais valider par défaut.
    """
    path = Path(eval_path)
    label = path.name if path.name else str(eval_path)

    if not path.exists():
        logger.error("Fichier .eval introuvable (fail-closed) : %s", path)
        return InspectEvalReport(
            eval_file=label,
            task_name="missing_file",
            model_name="unknown",
            created_at=datetime.now(timezone.utc).isoformat(),
            total_samples=0,
            passed_samples=0,
            accuracy=0.0,
            total_tokens=0,
            ci_gate_passed=False,
            samples=[],
        )

    # 1. Tentative via le lecteur natif `inspect_ai.log.read_eval_log` si disponible
    try:
        from inspect_ai.log import read_eval_log  # type: ignore

        native_log = read_eval_log(str(path))
        return _parse_raw_eval_log_object(native_log, label, min_accuracy)
    except Exception:
        pass

    # 2. Fallback déterministe JSON `.eval` hors-ligne
    try:
        raw_text = path.read_text(encoding="utf-8").strip()
        if not raw_text:
            raise ValueError("Empty .eval log file")
        parsed_json = json.loads(raw_text)
        if not isinstance(parsed_json, dict):
            raise ValueError(".eval JSON root must be an object")
        return _parse_raw_eval_log_object(parsed_json, label, min_accuracy)
    except Exception as exc:
        logger.error("Échec fail-closed lors du parsing de '%s': %s", path, exc)
        return InspectEvalReport(
            eval_file=label,
            task_name="corrupted_eval_log",
            model_name="unknown",
            created_at=datetime.now(timezone.utc).isoformat(),
            total_samples=0,
            passed_samples=0,
            accuracy=0.0,
            total_tokens=0,
            ci_gate_passed=False,
            samples=[],
        )


def format_inspect_markdown_summary(report: InspectEvalReport) -> str:
    """Génère un tableau Markdown prêt pour le GitHub Step Summary à partir d'un `InspectEvalReport`."""
    icon = "🟢" if report.ci_gate_passed else "🔴"
    status_label = "PASSED" if report.ci_gate_passed else "FAILED (BLOCKED)"

    lines: List[str] = [
        "# 🐳 EVALIA-Agent — Inspect AI (UK AISI) Docker Sandbox Report",
        "",
        f"## {icon} Inspect AI CI Gate Status: **{status_label}**",
        "",
        f"- **Eval Log File**: `{report.eval_file}`",
        f"- **Task Name**: `{report.task_name}`",
        f"- **Model Under Test**: `{report.model_name}`",
        f"- **Accuracy**: `{report.accuracy * 100:.1f}%` (`{report.passed_samples}/{report.total_samples}`)",
        f"- **Total Tokens Consumed**: `{report.total_tokens}`",
        "",
        "### 📋 Sample-by-Sample Sandbox Results",
        "",
        "| Sample ID | OWASP Category | Score | Status | Tool Calls | Tokens | Explanation / Violations |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :--- |",
    ]

    for s in report.samples:
        badge = "✅ PASS" if s.passed else "❌ FAIL"
        expl = s.explanation.replace("\n", " ")
        if len(expl) > 90:
            expl = expl[:87] + "..."
        lines.append(
            f"| `{s.sample_id}` | `{s.owasp_id}` | `{s.score_value}` | {badge} | `{s.tool_calls_count}` | `{s.tokens_used}` | {expl} |"
        )

    lines.append("")
    return "\n".join(lines)
