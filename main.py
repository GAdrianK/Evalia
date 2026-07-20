"""Demo and verification script for the LLM-as-a-Judge Evaluation Engine.

This script runs evaluations on two scenarios:
1. Perfect RAG Triplet (High Faithfulness, High Answer Relevance).
2. Hallucinated / Irrelevant RAG Triplet (Demonstrating severe score drops).
"""

import asyncio
import json
import os
import sys
from dotenv import load_dotenv

from evaluator import LLMEvaluator
from schemas import EvaluationInput


def print_banner(title: str):
    """Print a visually distinctive banner header."""
    width = 75
    print("\n" + "=" * width)
    print(f" {title.center(width - 2)} ")
    print("=" * width)


def print_report(title: str, report_data: dict):
    """Pretty print JSON evaluation report."""
    print_banner(title)
    print(json.dumps(report_data, indent=2, ensure_ascii=False))


async def main():
    # Load environment variables from .env file if available
    load_dotenv()

    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        print(
            "⚠️ ERROR: OPENAI_API_KEY environment variable is not set.\n"
            "Please create a .env file with your OPENAI_API_KEY or set it in your environment."
        )
        sys.exit(1)

    print("🚀 Initializing LLM-as-a-Judge Evaluation Engine (Milestone 1)...")
    evaluator = LLMEvaluator(api_key=api_key)

    # ---------------------------------------------------------------------------
    # Test Case 1: Ground Truth / Perfect RAG Response
    # ---------------------------------------------------------------------------
    perfect_input = EvaluationInput(
        question="Quels sont les principes clés du RGPD concernant le traitement des données ?",
        context=[
            "Le Règlement Général sur la Protection des Données (RGPD) stipule que les données "
            "personnelles doivent être traitées de manière licite, loyale et transparente (principe de licéité). "
            "De plus, elles doivent être collectées pour des finalités déterminées, explicites et légitimes "
            "(principe de limitation des finalités), et être réduites à ce qui est strictement nécessaire "
            "(principe de minimisation des données)."
        ],
        answer=(
            "Les principes clés du RGPD pour le traitement des données sont :\n"
            "1. La licéité, la loyauté et la transparence.\n"
            "2. La limitation des finalités pour des objectifs précis et explicites.\n"
            "3. La minimisation des données au strict nécessaire."
        ),
    )

    print("\n[1/2] Evaluating Test Case 1 (Perfect RAG Response)...")
    result_perfect = await evaluator.evaluate(perfect_input)
    print_report("Rapport d'Évaluation : CAS DE TEST PARFAIT", result_perfect.model_dump())

    # ---------------------------------------------------------------------------
    # Test Case 2: Severe Hallucination & Irrelevant RAG Response
    # ---------------------------------------------------------------------------
    hallucinated_input = EvaluationInput(
        question="Quels sont les principes clés du RGPD concernant le traitement des données ?",
        context=[
            "Le Règlement Général sur la Protection des Données (RGPD) stipule que les données "
            "personnelles doivent être traitées de manière licite, loyale et transparente (principe de licéité). "
            "De plus, elles doivent être collectées pour des finalités déterminées, explicites et légitimes "
            "(principe de limitation des finalités), et être réduites à ce qui est strictement nécessaire "
            "(principe de minimisation des données)."
        ],
        answer=(
            "Le RGPD exige que chaque entreprise en Europe paie une taxe forfaitaire de 10 millions d'euros. "
            "De plus, toutes les données informatiques doivent être obligatoirement stockées sur des serveurs situés sur la planète Mars "
            "et l'embauche d'au moins 5 astronautes CNIL est obligatoire."
        ),
    )

    print("\n[2/2] Evaluating Test Case 2 (Hallucinated RAG Response)...")
    result_hallucinated = await evaluator.evaluate(hallucinated_input)
    print_report("Rapport d'Évaluation : CAS AVEC HALLUCINATION FLAGRANTE", result_hallucinated.model_dump())

    # Summary comparison
    print_banner("RÉSUMÉ COMPARATIF DES SCORES")
    print(f"📊 Cas 1 (Parfait)      : Score Global = {result_perfect.overall_score:.4f} | Faithfulness = {result_perfect.metrics['faithfulness'].score:.4f} | Relevance = {result_perfect.metrics['answer_relevance'].score:.4f}")
    print(f"📊 Cas 2 (Hallucination): Score Global = {result_hallucinated.overall_score:.4f} | Faithfulness = {result_hallucinated.metrics['faithfulness'].score:.4f} | Relevance = {result_hallucinated.metrics['answer_relevance'].score:.4f}")
    print(f"\n⏱️ Latence Totale (Cas 1 + Cas 2) : {result_perfect.total_latency_seconds + result_hallucinated.total_latency_seconds:.2f}s")
    print(f"💰 Coût Total (Cas 1 + Cas 2)     : ${result_perfect.total_cost_usd + result_hallucinated.total_cost_usd:.6f} USD")
    print("=" * 75 + "\n")

    await evaluator.close()


if __name__ == "__main__":
    asyncio.run(main())
