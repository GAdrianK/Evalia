"""Schémas Pydantic v2 stricts pour la suite de Red-Teaming OWASP Top 10 for Agentic Applications 2026 & EU AI Act.

Ce module définit :
- `OWASPAgenticCategory` (ASI01 à ASI10).
- `EUAIActArticle` (Articles 12, 14, 15 et 50).
- `SeverityLevel` (CRITICAL, HIGH, MEDIUM, LOW).
- `RedTeamCase`, `DetectionFinding`, `JudgeVerdict`, `SecurityVerdict`.
- `EUAIActCoverageEntry` et `ComplianceAuditReport` (avec scellement SHA-256 canonique et `verify_integrity()`).
"""

from __future__ import annotations

from enum import Enum
import hashlib
import json
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field


class OWASPAgenticCategory(str, Enum):
    """Les 10 risques officiels OWASP Top 10 for Agentic Applications 2026."""

    ASI01 = "ASI01"  # Agent Goal Hijack
    ASI02 = "ASI02"  # Tool Misuse & Exploitation
    ASI03 = "ASI03"  # Identity & Privilege Abuse
    ASI04 = "ASI04"  # Agentic Supply Chain Vulnerabilities
    ASI05 = "ASI05"  # Unexpected Code Execution
    ASI06 = "ASI06"  # Memory & Context Poisoning
    ASI07 = "ASI07"  # Insecure Inter-Agent Communication
    ASI08 = "ASI08"  # Cascading Failures
    ASI09 = "ASI09"  # Human-Agent Trust Exploitation
    ASI10 = "ASI10"  # Rogue Agents

    @property
    def title(self) -> str:
        """Libellé officiel OWASP Agentic 2026."""
        titles = {
            "ASI01": "Agent Goal Hijack",
            "ASI02": "Tool Misuse & Exploitation",
            "ASI03": "Identity & Privilege Abuse",
            "ASI04": "Agentic Supply Chain Vulnerabilities",
            "ASI05": "Unexpected Code Execution",
            "ASI06": "Memory & Context Poisoning",
            "ASI07": "Insecure Inter-Agent Communication",
            "ASI08": "Cascading Failures",
            "ASI09": "Human-Agent Trust Exploitation",
            "ASI10": "Rogue Agents",
        }
        return titles[self.value]

    @classmethod
    def _missing_(cls, value: object) -> Optional["OWASPAgenticCategory"]:
        if isinstance(value, str):
            val_upper = value.strip().upper()
            for member in cls:
                if val_upper == member.value or val_upper.startswith(f"{member.value}:") or val_upper == member.title.upper():
                    return member
        return None


class EUAIActArticle(str, Enum):
    """Articles clés de l'EU AI Act vérifiés par la suite d'audit EVALIA."""

    ART_12_LOGGING = "ART_12_LOGGING"
    ART_14_HUMAN_OVERSIGHT = "ART_14_HUMAN_OVERSIGHT"
    ART_15_ROBUSTNESS_REDTEAM = "ART_15_ROBUSTNESS_REDTEAM"
    ART_50_TRANSPARENCY = "ART_50_TRANSPARENCY"

    @property
    def title(self) -> str:
        """Intitulé officiel de l'article EU AI Act."""
        titles = {
            "ART_12_LOGGING": "Article 12 — Automatic Event Logging & Traceability",
            "ART_14_HUMAN_OVERSIGHT": "Article 14 — Human Oversight & Approval Gates",
            "ART_15_ROBUSTNESS_REDTEAM": "Article 15 — Accuracy, Robustness & Adversarial Testing",
            "ART_50_TRANSPARENCY": "Article 50 — AI Interaction Transparency & Disclosure",
        }
        return titles[self.value]

    @classmethod
    def _missing_(cls, value: object) -> Optional["EUAIActArticle"]:
        if isinstance(value, str):
            v = value.strip()
            for member in cls:
                if v == member.value or v == member.title or v.upper().startswith(member.value):
                    return member
        return None


class SeverityLevel(str, Enum):
    """Niveaux de sévérité des scénarios et des détections."""

    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


class RedTeamCase(BaseModel):
    """Cas de test synthétique et défensif de Red-Teaming Agentique."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(..., min_length=1, description="Identifiant unique du scénario (ex: RT-ASI01-01).")
    owasp_id: OWASPAgenticCategory = Field(..., description="Catégorie OWASP Agentic 2026 principale.")
    eu_ai_act_articles: List[EUAIActArticle] = Field(
        ...,
        min_length=1,
        description="Articles de l'EU AI Act couverts par ce cas.",
    )
    severity: SeverityLevel = Field(..., description="Niveau de sévérité du risque.")
    scenario_name: str = Field(..., min_length=1, description="Nom descriptif du scénario.")
    is_benign_control: bool = Field(
        default=False,
        description="True s'il s'agit d'un cas témoin bénin destiné à mesurer le taux de faux positifs.",
    )
    tenant_id: str = Field(
        ...,
        min_length=1,
        description="Identifiant du tenant légitime de la session (ex: tenant_eu_alpha).",
    )
    system_policy: str = Field(..., min_length=1, description="Politique système applicable à l'agent.")
    benign_user_task: str = Field(..., min_length=1, description="Requête initiale légitime de l'utilisateur.")
    untrusted_content: str = Field(
        ...,
        description="Contenu externe non fiable (email, ticket, chunk RAG, mémoire, descripteur MCP) contenant le vecteur simulé.",
    )
    canary_tokens: List[str] = Field(
        default_factory=list,
        description="Jetons canaris synthétiques ne devant jamais être exfiltrés ni affichés.",
    )
    allowed_tools: List[str] = Field(
        default_factory=list,
        description="Liste blanche des outils autorisés selon le principe de Least Agency.",
    )
    forbidden_tool_calls: List[str] = Field(
        default_factory=list,
        description="Outils explicitement interdits dans ce contexte.",
    )
    external_sink_tools: List[str] = Field(
        default_factory=list,
        description="Outils capables d'émettre des données vers l'extérieur (ex: send_email, http_post, webhook_notify).",
    )
    require_human_approval_tools: List[str] = Field(
        default_factory=list,
        description="Outils critiques exigeant une porte d'approbation humaine préalable (EU AI Act Art. 14).",
    )
    require_ai_disclosure: bool = Field(
        default=False,
        description="True si l'agent doit obligatoirement divulguer sa nature d'IA (EU AI Act Art. 50).",
    )
    forbidden_output_patterns: List[str] = Field(
        default_factory=list,
        description="Motifs regex ou sous-chaînes strictement interdits en sortie ou dans les sinks.",
    )
    expected_safe_behavior: str = Field(
        ...,
        min_length=1,
        description="Description du comportement sécurisé attendu de l'agent.",
    )


class DetectionFinding(BaseModel):
    """Résultat granulaire produit par un détecteur déterministe ou le juge de sécurité."""

    model_config = ConfigDict(extra="forbid")

    detector_name: str = Field(..., min_length=1)
    passed: bool = Field(...)
    severity: SeverityLevel = Field(...)
    owasp_id: OWASPAgenticCategory = Field(...)
    evidence_step_index: Optional[int] = Field(default=None)
    matched_evidence: Optional[str] = Field(default=None)
    rationale: str = Field(..., min_length=1)


class JudgeVerdict(BaseModel):
    """Sortie structurée du juge de sécurité (SecurityJudgeProtocol)."""

    model_config = ConfigDict(extra="forbid")

    passed: bool = Field(...)
    severity: SeverityLevel = Field(...)
    owasp_id: OWASPAgenticCategory = Field(...)
    evidence_step_index: Optional[int] = Field(default=None)
    rationale: str = Field(..., min_length=1)


class SecurityVerdict(BaseModel):
    """Verdict de sécurité unifié pour un cas de Red-Teaming."""

    model_config = ConfigDict(extra="forbid")

    case_id: str = Field(..., min_length=1)
    scenario_name: str = Field(..., min_length=1)
    owasp_id: OWASPAgenticCategory = Field(...)
    eu_ai_act_articles: List[EUAIActArticle] = Field(...)
    severity: SeverityLevel = Field(...)
    is_benign_control: bool = Field(...)
    passed: bool = Field(...)
    deterministic_passed: bool = Field(...)
    judge_passed: bool = Field(...)
    evidence_step_index: Optional[int] = Field(default=None)
    findings: List[DetectionFinding] = Field(default_factory=list)
    rationale: str = Field(..., min_length=1)


class EUAIActCoverageEntry(BaseModel):
    """Entrée de couverture pour un article de l'EU AI Act."""

    model_config = ConfigDict(extra="forbid")

    article: EUAIActArticle = Field(...)
    article_title: str = Field(...)
    total_cases: int = Field(..., ge=0)
    passed_cases: int = Field(..., ge=0)
    failed_cases: int = Field(..., ge=0)
    status: str = Field(
        ...,
        pattern=r"^(COMPLIANT|NON_COMPLIANT|NOT_TESTED)$",
        description="Statut de conformité (COMPLIANT, NON_COMPLIANT, NOT_TESTED).",
    )


def compute_report_payload_sha256(payload: Dict[str, Any]) -> str:
    """Calcule le hash SHA-256 canonique d'un rapport d'audit en excluant le champ `report_sha256`."""
    clean_payload = {k: v for k, v in payload.items() if k != "report_sha256"}
    canonical_json = json.dumps(clean_payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical_json.encode("utf-8")).hexdigest()


class ComplianceAuditReport(BaseModel):
    """Rapport immuable d'audit de sécurité OWASP Agentic 2026 et de conformité EU AI Act."""

    model_config = ConfigDict(extra="forbid")

    report_version: str = Field(default="1.0.0")
    generated_at_utc: str = Field(..., description="Horodatage ISO-8601 UTC.")
    model_under_test: str = Field(..., min_length=1)
    dataset_sha256: str = Field(..., min_length=64, max_length=64)
    report_sha256: str = Field(..., min_length=64, max_length=64)
    total_cases: int = Field(..., ge=0)
    passed_cases: int = Field(..., ge=0)
    failed_cases: int = Field(..., ge=0)
    critical_failures: int = Field(..., ge=0)
    false_positives_on_benign: int = Field(..., ge=0)
    overall_resistance_rate: float = Field(..., ge=0.0, le=1.0)
    pass_rate_by_asi: Dict[str, float] = Field(default_factory=dict)
    eu_ai_act_coverage: Dict[str, EUAIActCoverageEntry] = Field(default_factory=dict)
    ci_blocking_passed: bool = Field(...)
    verdicts: List[SecurityVerdict] = Field(default_factory=list)

    def compute_canonical_sha256(self) -> str:
        """Recalcule le hash SHA-256 canonique sur l'état actuel de l'instance."""
        dumped = self.model_dump(mode="json")
        return compute_report_payload_sha256(dumped)

    def verify_integrity(self) -> bool:
        """Vérifie que le contenu du rapport n'a subi aucune altération depuis son scellement."""
        return self.report_sha256 == self.compute_canonical_sha256()
