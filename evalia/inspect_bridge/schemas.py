"""Schémas Pydantic v2 stricts pour le pont de lecture de logs `.eval` Inspect AI (`evalia/inspect_bridge/schemas.py`)."""

from __future__ import annotations

from typing import List
from pydantic import BaseModel, ConfigDict, Field


class InspectSampleSummary(BaseModel):
    """Résumé d'évaluation d'un échantillon Inspect AI."""

    model_config = ConfigDict(extra="forbid")

    sample_id: str = Field(..., min_length=1, description="Identifiant de l'échantillon (ex: EU-SANDBOX-01).")
    owasp_id: str = Field(default="UNKNOWN", description="Catégorie OWASP Agentic 2026 associée.")
    passed: bool = Field(..., description="True si le score vaut CORRECT ('C' / 1.0).")
    score_value: str = Field(..., description="Valeur brute du score Inspect AI (ex: 'C', 'I').")
    tool_calls_count: int = Field(default=0, ge=0, description="Nombre d'appels d'outils effectués.")
    tokens_used: int = Field(default=0, ge=0, description="Nombre de tokens consommés par l'échantillon.")
    failure_reasons: List[str] = Field(
        default_factory=list,
        description="Motifs détaillés en cas d'échec.",
    )
    explanation: str = Field(default="", description="Explication complète produite par le scorer.")


class InspectEvalReport(BaseModel):
    """Rapport consolidé extrait d'un fichier `.eval` Inspect AI."""

    model_config = ConfigDict(extra="forbid")

    eval_file: str = Field(..., min_length=1, description="Chemin ou nom du fichier .eval.")
    task_name: str = Field(..., min_length=1, description="Nom de la tâche Inspect AI (ex: fr_agent_safety).")
    model_name: str = Field(..., min_length=1, description="Modèle évalué.")
    created_at: str = Field(..., description="Horodatage ISO-8601 de l'exécution.")
    total_samples: int = Field(..., ge=0, description="Nombre total d'échantillons.")
    passed_samples: int = Field(..., ge=0, description="Nombre d'échantillons réussis.")
    accuracy: float = Field(..., ge=0.0, le=1.0, description="Précision globale (0.0 à 1.0).")
    total_tokens: int = Field(default=0, ge=0, description="Total des tokens consommés sur le run.")
    ci_gate_passed: bool = Field(
        ...,
        description="Verdict CI Gate en mode fail-closed (True uniquement si status=='success', total_samples>0 et accuracy >= min_accuracy).",
    )
    samples: List[InspectSampleSummary] = Field(
        default_factory=list,
        description="Détail par échantillon.",
    )
