"""Background task workers executing evaluations and dataset generation with live database updates."""

from datetime import datetime
import json
import logging
import os
import traceback
from typing import List, Optional

from api.database import AsyncSessionLocal
from api.models import EvaluationJob, JobStatus
from dataset_generator import SyntheticDataGenerator
from evaluator import LLMEvaluator
from schemas import EvaluationInput

logger = logging.getLogger("eval_platform.tasks")


async def run_evaluation_worker(
    job_id: str,
    items: List[EvaluationInput],
    api_key: Optional[str] = None,
) -> None:
    """Execute evaluation items asynchronously in background, updating DB state live per item.

    Args:
        job_id: Unique database job identifier.
        items: List of EvaluationInput RAG Triplets.
        api_key: Optional OpenAI API key override.
    """
    effective_api_key = api_key or os.getenv("OPENAI_API_KEY")

    async with AsyncSessionLocal() as session:
        # Fetch job record
        job = await session.get(EvaluationJob, job_id)
        if not job:
            logger.error(f"Job {job_id} not found in database.")
            return

        try:
            # Update job state to RUNNING
            job.status = JobStatus.RUNNING.value
            job.total_items = len(items)
            job.processed_items = 0
            job.progress = 0
            await session.commit()

            evaluator = LLMEvaluator(api_key=effective_api_key)
            results_list = []
            accumulated_cost = 0.0

            for idx, item in enumerate(items, start=1):
                # Evaluate individual RAG Triplet
                eval_res = await evaluator.evaluate(item)
                results_list.append(eval_res.model_dump())
                accumulated_cost += eval_res.total_cost_usd

                # Live DB update per item
                job.processed_items = idx
                job.progress = int((idx / len(items)) * 100)
                job.cost_usd = round(accumulated_cost, 6)
                await session.commit()

            await evaluator.close()

            # Mark job as COMPLETED
            job.status = JobStatus.COMPLETED.value
            job.progress = 100
            job.completed_at = datetime.utcnow()
            job.result_json = json.dumps(results_list, ensure_ascii=False)
            await session.commit()
            logger.info(f"Job {job_id} successfully completed.")

        except Exception as exc:
            logger.error(f"Job {job_id} failed with error: {exc}\n{traceback.format_exc()}")
            job.status = JobStatus.FAILED.value
            job.completed_at = datetime.utcnow()
            job.error_message = f"{type(exc).__name__}: {str(exc)}"
            await session.commit()


async def run_dataset_generation_worker(
    job_id: str,
    document_text: str,
    source_name: str,
    num_items: int,
    mutation_probability: float,
    api_key: Optional[str] = None,
) -> None:
    """Execute synthetic dataset generation asynchronously in background, updating DB state.

    Args:
        job_id: Unique database job identifier.
        document_text: Raw document text to ingest and chunk.
        source_name: Label for source document.
        num_items: Number of synthetic QA items to generate.
        mutation_probability: Probability of applying Evol-Instruct mutations.
        api_key: Optional OpenAI API key override.
    """
    effective_api_key = api_key or os.getenv("OPENAI_API_KEY")

    async with AsyncSessionLocal() as session:
        job = await session.get(EvaluationJob, job_id)
        if not job:
            logger.error(f"Job {job_id} not found in database.")
            return

        try:
            job.status = JobStatus.RUNNING.value
            job.total_items = num_items
            job.processed_items = 0
            job.progress = 10
            await session.commit()

            generator = SyntheticDataGenerator(
                model_name="gpt-4o-mini", api_key=effective_api_key
            )
            dataset = await generator.generate_from_text(
                text=document_text,
                source_name=source_name,
                num_items=num_items,
                mutation_probability=mutation_probability,
            )

            job.status = JobStatus.COMPLETED.value
            job.processed_items = num_items
            job.progress = 100
            job.cost_usd = dataset.total_cost_usd
            job.completed_at = datetime.utcnow()
            job.result_json = json.dumps(dataset.model_dump(), ensure_ascii=False)
            await session.commit()
            logger.info(f"Dataset generation job {job_id} successfully completed.")

        except Exception as exc:
            logger.error(
                f"Dataset generation job {job_id} failed with error: {exc}\n{traceback.format_exc()}"
            )
            job.status = JobStatus.FAILED.value
            job.completed_at = datetime.utcnow()
            job.error_message = f"{type(exc).__name__}: {str(exc)}"
            await session.commit()
