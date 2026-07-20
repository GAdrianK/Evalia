"""Demo script for Milestone 2: Synthetic Dataset Generator for RAG (Evol-Instruct).

Ingests a sample Markdown document, chunks it, generates 5 complex test items with mutations,
exports them to `test_dataset.json`, and demonstrates evaluation with Milestone 1's LLMEvaluator.
"""

import asyncio
import json
import os
import sys
from dotenv import load_dotenv

from dataset_generator import SyntheticDataGenerator
from evaluator import LLMEvaluator


SAMPLE_MARKDOWN_DOC = """
# Architecture de Sécurité et de Conformité de la Plateforme Cloud AI

## 1. Gestion des Accès et Identités (IAM)
La plateforme Cloud AI met en œuvre un contrôle d'accès basé sur les rôles (RBAC) combiné au principe de moindre privilège. 
Chaque utilisateur et service applicatif doit s'authentifier via un jeton OAuth2 / OIDC avec une durée de validité maximale de 60 minutes.
Les clés d'API générées pour les intégrations tierces doivent être renouvelées obligatoirement tous les 90 jours. Tout accès non autorisé déclenche un verrouillage automatique du compte après 3 tentatives infructueuses consécutives.

## 2. Chiffrement des Données et Confidentialité
Toutes les données au repos sont chiffrées en utilisant l'algorithme AES-256 avec des clés gérées via le service KMS (Key Management Service).
Les données en transit sont systématiquement protégées par le protocole TLS 1.3 avec chiffrement de bout en bout. 
Pour respecter la conformité RGPD, les données à caractère personnel (DCP) des utilisateurs européens sont hébergées exclusivement dans la région AWS `eu-west-3` (Paris) et sont soumises à une politique de rétention stricte de 36 mois après la fermeture du compte.

## 3. Supervision, Audits et Logs de Sécurité
Les journaux d'audit (audit logs) enregistrent l'intégralité des requêtes d'inférence LLM, incluant les identifiants d'utilisateur, les horodatages UTC précis, les métriques d'utilisation des jetons et les hashs SHA-256 des prompts.
Les logs de sécurité sont centralisés dans un Data Lake sécurisé et conservés pendant une durée minimale de 12 mois à des fins d'analyse légale.
Un scan d'analyse des vulnérabilités des conteneurs Docker est exécuté automatiquement chaque nuit à 02:00 UTC via l'outil Trivy.

## 4. Sauvegardes et Plan de Reprise d'Activité (PRA)
Les sauvegardes de la base de données vectorielle Qdrant sont effectuées toutes les 4 heures avec réplication asynchrone cross-région vers `eu-central-1` (Francfort).
L'objectif de durée maximale d'interruption admissible (RTO) est fixé à 15 minutes, tandis que l'objectif de perte de données maximale admissible (RPO) est de 5 minutes.
En cas de désastre majeur, le basculement automatique vers le cluster de secours est orchestré par Kubernetes via Istio Service Mesh.
"""


def print_banner(title: str):
    """Print a visually distinctive banner header."""
    width = 75
    print("\n" + "=" * width)
    print(f" {title.center(width - 2)} ")
    print("=" * width)


async def main():
    load_dotenv()
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        print(
            "⚠️ ERROR: OPENAI_API_KEY environment variable is not set.\n"
            "Please configure your OPENAI_API_KEY in a .env file."
        )
        sys.exit(1)

    print_banner("JALON 2 : Générateur de Datasets Synthétiques RAG (Evol-Instruct)")

    # Initialize generator
    generator = SyntheticDataGenerator(model_name="gpt-4o-mini", api_key=api_key)

    print("📄 Ingestion et découpage (chunking) du document Markdown d'exemple...")
    dataset = await generator.generate_from_text(
        text=SAMPLE_MARKDOWN_DOC,
        source_name="cloud_ai_security_spec.md",
        num_items=5,
        mutation_probability=0.6,
        chunk_size=600,
        chunk_overlap=100,
    )

    # Output Dataset Summary
    print_banner("RÉSUMÉ DU DATASET SYNTHÉTIQUE GÉNÉRÉ")
    print(f"📦 Nombre d'éléments générés : {dataset.total_items}")
    print(f"🔤 Consommation totale jetons : {dataset.total_tokens} tokens")
    print(f"💰 Coût estimé génération    : ${dataset.total_cost_usd:.6f} USD")

    mutation_counts = {}
    for item in dataset.items:
        m_type = item.mutation_type.value
        mutation_counts[m_type] = mutation_counts.get(m_type, 0) + 1

    print("\n📊 Répartition des Mutations (Evol-Instruct) :")
    for m_type, count in mutation_counts.items():
        print(f"   - {m_type.upper():<15} : {count} éléments")

    # Export to JSON
    output_filename = "test_dataset.json"
    dataset.to_json(output_filename)
    print(f"\n💾 Dataset exporté avec succès dans le fichier : '{output_filename}'")

    # Display samples
    print_banner("EXEMPLES D'ÉLÉMENTS DU DATASET SYNTHÉTIQUE")
    for i, item in enumerate(dataset.items, start=1):
        print(f"\n--- ÉLÉMENT #{i} [Mutation: {item.mutation_type.value.upper()}] ---")
        print(f"❓ Question        : {item.question}")
        print(f"💡 Ground Truth    : {item.ground_truth}")
        print(f"🧠 Rationale       : {item.evolution_rationale}")
        print(f"📜 Contextes ({len(item.context)}) : {item.context[0][:120]}...")

    # ---------------------------------------------------------------------------
    # Integration Test: Run Milestone 1 LLMEvaluator on the synthetic dataset!
    # ---------------------------------------------------------------------------
    print_banner("TEST D'INTÉGRATION : ÉVALUATION DES ITEMS VIA LE JALON 1")
    eval_inputs = dataset.to_evaluation_inputs()
    evaluator = LLMEvaluator(api_key=api_key)

    print("🚀 Évaluation du premier item synthétique via LLMEvaluator...")
    eval_result = await evaluator.evaluate(eval_inputs[0])

    print("\n📊 Résultat de l'Évaluation du Jalon 1 sur l'item synthétique #1 :")
    print(f"   - Score Global     : {eval_result.overall_score:.4f}")
    print(f"   - Faithfulness     : {eval_result.metrics['faithfulness'].score:.4f}")
    print(f"   - Answer Relevance : {eval_result.metrics['answer_relevance'].score:.4f}")
    print(f"   - Coût Évaluation  : ${eval_result.total_cost_usd:.6f} USD")

    await evaluator.close()
    print_banner("JALON 2 TERMINÉ AVEC SUCCÈS")


if __name__ == "__main__":
    asyncio.run(main())
