"""Integration test script for Milestone 3 API endpoints.

Simulates client interactions by submitting asynchronous evaluation and dataset generation jobs,
then polling the status endpoint until job completion.
"""

import asyncio
import json
import os
import sys
from dotenv import load_dotenv
import httpx

from main_jalon3 import app


def print_banner(title: str):
    """Print visually distinct banner header."""
    width = 75
    print("\n" + "=" * width)
    print(f" {title.center(width - 2)} ")
    print("=" * width)


def render_progress_bar(progress: int, length: int = 25) -> str:
    """Render a clean ASCII progress bar."""
    filled = int(length * progress / 100)
    bar = "█" * filled + "░" * (length - filled)
    return f"[{bar}] {progress}%"


async def main():
    load_dotenv()
    if not os.getenv("OPENAI_API_KEY"):
        print("⚠️ OPENAI_API_KEY is not set. Please configure it in your .env file.")
        sys.exit(1)

    print_banner("TEST D'INTÉGRATION : API ASYNCHRONE & POLLING (JALON 3)")

    # Ensure DB tables are initialized
    from api.database import init_db
    await init_db()

    # Use httpx AsyncClient connected directly to ASGI FastAPI app
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:

        # ---------------------------------------------------------------------------
        # Step 1: POST /api/v1/evaluations/run
        # ---------------------------------------------------------------------------
        print("\n1️⃣ Envoi de la requête d'évaluation POST /api/v1/evaluations/run...")

        eval_payload = {
            "items": [
                {
                    "question": "Quelle est la durée maximale d'un jeton OAuth2 ?",
                    "context": [
                        "Chaque utilisateur et service applicatif doit s'authentifier via un jeton OAuth2 / OIDC avec une durée de validité maximale de 60 minutes."
                    ],
                    "answer": "La durée de validité maximale d'un jeton OAuth2 est de 60 minutes.",
                },
                {
                    "question": "Où sont hébergées les données RGPD des utilisateurs européens ?",
                    "context": [
                        "Pour respecter la conformité RGPD, les données des utilisateurs européens sont hébergées exclusivement dans la région AWS eu-west-3 (Paris)."
                    ],
                    "answer": "Elles sont hébergées sur la planète Mars.",  # Intentional hallucination
                },
            ]
        }

        response = await client.post("/api/v1/evaluations/run", json=eval_payload)
        assert response.status_code == 202, f"Expected HTTP 202, got {response.status_code}"
        created_data = response.json()
        job_id = created_data["job_id"]
        print(f"✅ Job créé avec succès (HTTP 202) ! Job ID: {job_id}")

        # ---------------------------------------------------------------------------
        # Step 2: Polling GET /api/v1/evaluations/status/{job_id}
        # ---------------------------------------------------------------------------
        print(f"\n2️⃣ Début du Polling de l'état du Job '{job_id}'...")

        while True:
            status_resp = await client.get(f"/api/v1/evaluations/status/{job_id}")
            assert status_resp.status_code == 200
            status_data = status_resp.json()

            job_status = status_data["status"]
            progress = status_data["progress"]
            processed = status_data["processed_items"]
            total = status_data["total_items"]
            cost = status_data["cost_usd"]

            print(
                f"   ⏳ Statut: {job_status:<10} | {render_progress_bar(progress)} | Items: {processed}/{total} | Coût: ${cost:.6f}"
            )

            if job_status in ["COMPLETED", "FAILED"]:
                break
            await asyncio.sleep(1.5)

        print_banner("RÉSULTAT DU JOB D'ÉVALUATION COMPLÉTÉ")
        print(json.dumps(status_data, indent=2, ensure_ascii=False))

        # ---------------------------------------------------------------------------
        # Step 3: POST /api/v1/datasets/generate & Polling
        # ---------------------------------------------------------------------------
        print("\n3️⃣ Envoi de la requête de génération POST /api/v1/datasets/generate...")

        dataset_payload = {
            "document_text": (
                "Les clés d'API générées pour les intégrations tierces doivent être renouvelées obligatoirement tous les 90 jours. "
                "Toutes les données au repos sont chiffrées en utilisant AES-256."
            ),
            "source_name": "test_spec.md",
            "num_items": 2,
            "mutation_probability": 0.5,
        }

        gen_resp = await client.post("/api/v1/datasets/generate", json=dataset_payload)
        assert gen_resp.status_code == 202
        gen_job_id = gen_resp.json()["job_id"]
        print(f"✅ Job de génération de dataset créé (HTTP 202) ! Job ID: {gen_job_id}")

        print(f"\n4️⃣ Polling du Job de Génération '{gen_job_id}'...")
        while True:
            status_resp = await client.get(f"/api/v1/evaluations/status/{gen_job_id}")
            status_data = status_resp.json()
            job_status = status_data["status"]
            progress = status_data["progress"]

            print(
                f"   ⏳ Statut: {job_status:<10} | {render_progress_bar(progress)} | Coût: ${status_data['cost_usd']:.6f}"
            )

            if job_status in ["COMPLETED", "FAILED"]:
                break
            await asyncio.sleep(1.5)

        print_banner("RÉSULTAT DU JOB DE GÉNÉRATION COMPLÉTÉ")
        print(json.dumps(status_data, indent=2, ensure_ascii=False))

        print_banner("TEST D'INTÉGRATION JALON 3 RÉUSSI AVEC SUCCÈS")


if __name__ == "__main__":
    asyncio.run(main())
