"""Tests de caractérisation du moteur de fidélité atomique existant et du seuil bloquant 0.85.

Ces tests verrouillent le comportement actuel de :
- `FaithfulnessMetric` (décomposition en statements, vérification contextuelle, score = supported / total).
- `AnswerRelevanceMetric` (rétro-génération de 3 questions et similarité cosinus).
- `LLMEvaluator` (agrégation parallèle et calcul des coûts).
- `ci/eval_runner.py` et `ci/report_formatter.py` (seuil bloquant `--min-faithfulness 0.85`).
"""

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
import pytest

from evaluator import LLMEvaluator
from metrics import AnswerRelevanceMetric, FaithfulnessMetric
from schemas import (
    EvaluationInput,
    RetroGeneratedQuestions,
    StatementDecomposition,
    StatementVerdict,
    StatementsVerificationResult,
)
from ci.eval_runner import parse_args
from ci.report_formatter import format_markdown_report


def _make_mock_parse_response(parsed_obj, prompt_tokens: int = 100, completion_tokens: int = 50):
    """Construit une fausse réponse OpenAI `beta.chat.completions.parse`."""
    return SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(parsed=parsed_obj))],
        usage=SimpleNamespace(prompt_tokens=prompt_tokens, completion_tokens=completion_tokens),
    )


def _make_mock_embeddings_response(vectors, prompt_tokens: int = 40):
    """Construit une fausse réponse OpenAI `embeddings.create`."""
    return SimpleNamespace(
        data=[SimpleNamespace(embedding=vec) for vec in vectors],
        usage=SimpleNamespace(prompt_tokens=prompt_tokens),
    )


@pytest.mark.asyncio
async def test_faithfulness_metric_atomic_score_calculation():
    """Vérifie le calcul exact du score de fidélité atomique (supported / total)."""
    mock_client = MagicMock()
    decomp = StatementDecomposition(
        statements=[
            "Les données sont hébergées à Paris (eu-west-3).",
            "Les jetons OAuth2 expirent après 60 minutes.",
            "Le chiffrement utilisé est AES-256.",
            "Un serveur de secours est sur la Lune.",  # Hallucination
        ]
    )
    verif = StatementsVerificationResult(
        verdicts=[
            StatementVerdict(
                statement=decomp.statements[0],
                verdict=True,
                reason="Explicitement mentionné dans le contexte.",
            ),
            StatementVerdict(
                statement=decomp.statements[1],
                verdict=True,
                reason="Explicitement mentionné dans le contexte.",
            ),
            StatementVerdict(
                statement=decomp.statements[2],
                verdict=True,
                reason="Explicitement mentionné dans le contexte.",
            ),
            StatementVerdict(
                statement=decomp.statements[3],
                verdict=False,
                reason="Aucune mention de la Lune dans le contexte.",
            ),
        ]
    )

    mock_client.beta.chat.completions.parse = AsyncMock(
        side_effect=[
            _make_mock_parse_response(decomp, prompt_tokens=120, completion_tokens=40),
            _make_mock_parse_response(verif, prompt_tokens=200, completion_tokens=80),
        ]
    )

    metric = FaithfulnessMetric(model_name="gpt-4o-mini")
    inp = EvaluationInput(
        question="Quelle est l'architecture de sécurité ?",
        context=["Hébergement Paris eu-west-3, OAuth2 60 min, AES-256."],
        answer="Paris eu-west-3, OAuth2 60 min, AES-256, et serveur sur la Lune.",
    )

    result = await metric.evaluate(inp, mock_client)

    assert result.name == "faithfulness"
    assert result.score == 0.75  # 3 / 4 statements supportés (< 0.85)
    assert result.reasoning["supported_statements_count"] == 3
    assert result.reasoning["total_statements_count"] == 4
    assert result.total_tokens == 440


@pytest.mark.asyncio
async def test_faithfulness_metric_empty_statements_edge_case():
    """Fige le comportement historique lorsque 0 déclaration est extraite (score = 1.0)."""
    mock_client = MagicMock()
    decomp = StatementDecomposition(statements=[])
    mock_client.beta.chat.completions.parse = AsyncMock(
        return_value=_make_mock_parse_response(decomp, prompt_tokens=50, completion_tokens=10)
    )

    metric = FaithfulnessMetric()
    inp = EvaluationInput(question="?", context=["Contexte"], answer="")
    result = await metric.evaluate(inp, mock_client)

    assert result.score == 1.0
    assert result.reasoning == {"statements": [], "verdicts": []}


def test_ci_blocking_threshold_is_locked_at_0_85(monkeypatch):
    """Vérifie que le seuil bloquant par défaut du runner CI est strictement 0.85."""
    monkeypatch.setattr("sys.argv", ["eval_runner.py"])
    args = parse_args()
    assert args.min_faithfulness == 0.85
    assert args.min_relevance == 0.80

    # Rapport en échec sous 0.85 (ex: 0.84)
    failed_report = format_markdown_report(
        results=[
            {
                "input": {"question": "Q1"},
                "metrics": {
                    "faithfulness": {"score": 0.84, "reasoning": {"verdicts": []}},
                    "answer_relevance": {"score": 0.90},
                },
            }
        ],
        min_faithfulness=0.85,
        min_relevance=0.80,
    )
    assert "RAG Quality Gate Status: **FAILED**" in failed_report

    # Rapport validé à 0.85 exact
    passed_report = format_markdown_report(
        results=[
            {
                "input": {"question": "Q1"},
                "metrics": {
                    "faithfulness": {"score": 0.85, "reasoning": {"verdicts": []}},
                    "answer_relevance": {"score": 0.80},
                },
            }
        ],
        min_faithfulness=0.85,
        min_relevance=0.80,
    )
    assert "RAG Quality Gate Status: **PASSED**" in passed_report


@pytest.mark.asyncio
async def test_llm_evaluator_parallel_orchestration():
    """Vérifie l'orchestration parallèle de LLMEvaluator avec Faithfulness + AnswerRelevance."""
    mock_client = MagicMock()
    mock_client.close = AsyncMock()

    decomp = StatementDecomposition(statements=["Paris est la capitale de la France."])
    verif = StatementsVerificationResult(
        verdicts=[
            StatementVerdict(
                statement="Paris est la capitale de la France.",
                verdict=True,
                reason="Supporté.",
            )
        ]
    )
    retro = RetroGeneratedQuestions(
        questions=[
            "Quelle est la capitale de la France ?",
            "Quelle ville est la capitale française ?",
            "Où se trouve la capitale de la France ?",
        ]
    )

    async def parse_router(*args, **kwargs):
        resp_format = kwargs.get("response_format")
        if resp_format is StatementDecomposition:
            return _make_mock_parse_response(decomp)
        if resp_format is StatementsVerificationResult:
            return _make_mock_parse_response(verif)
        if resp_format is RetroGeneratedQuestions:
            return _make_mock_parse_response(retro)
        raise AssertionError(f"Unexpected response_format: {resp_format}")

    mock_client.beta.chat.completions.parse = AsyncMock(side_effect=parse_router)
    mock_client.embeddings.create = AsyncMock(
        return_value=_make_mock_embeddings_response(
            [[1.0, 0.0], [1.0, 0.0], [1.0, 0.0], [1.0, 0.0]]
        )
    )

    evaluator = LLMEvaluator(client=mock_client)
    inp = EvaluationInput(
        question="Quelle est la capitale de la France ?",
        context=["Paris est la capitale de la France."],
        answer="Paris est la capitale de la France.",
    )
    res = await evaluator.evaluate(inp)

    assert res.metrics["faithfulness"].score == 1.0
    assert res.metrics["answer_relevance"].score == 1.0
    assert res.overall_score == 1.0
    await evaluator.close()
