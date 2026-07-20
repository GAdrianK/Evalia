"""FastAPI router exposing evaluation and synthetic dataset endpoints under /api/v1."""

import json
import uuid
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from api.database import get_async_db
from api.models import EvaluationJob, JobStatus, JobType
from api.schemas import (
    JobCreatedResponse,
    JobStatusResponse,
    LaunchDatasetGenInput,
    LaunchEvaluationInput,
)
from api.tasks import run_dataset_generation_worker, run_evaluation_worker

router = APIRouter(prefix="/api/v1", tags=["LLM Evaluation & Datasets"])


@router.post(
    "/evaluations/run",
    response_model=JobCreatedResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Launch async RAG evaluation job",
)
async def launch_evaluation(
    payload: LaunchEvaluationInput,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_async_db),
):
    """Enqueues an asynchronous RAG evaluation task and returns HTTP 202 instantly."""
    job_id = str(uuid.uuid4())

    job = EvaluationJob(
        id=job_id,
        job_type=JobType.EVALUATION.value,
        status=JobStatus.PENDING.value,
        total_items=len(payload.items),
        processed_items=0,
        progress=0,
        cost_usd=0.0,
    )
    db.add(job)
    await db.commit()

    # Schedule background worker execution
    background_tasks.add_task(run_evaluation_worker, job_id, payload.items)

    return JobCreatedResponse(
        job_id=job_id,
        status=JobStatus.PENDING,
        message="Tâche d'évaluation d'arrière-plan initialisée avec succès.",
    )


@router.get(
    "/evaluations/status/{job_id}",
    response_model=JobStatusResponse,
    summary="Poll job status, progress, and results",
)
async def get_job_status(
    job_id: str,
    db: AsyncSession = Depends(get_async_db),
):
    """Retrieve real-time execution status, progress percentage, and final results for a job."""
    job = await db.get(EvaluationJob, job_id)
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Job avec l'identifiant '{job_id}' introuvable.",
        )

    parsed_result = None
    if job.result_json:
        try:
            parsed_result = json.loads(job.result_json)
        except Exception:
            parsed_result = job.result_json

    return JobStatusResponse(
        job_id=job.id,
        job_type=JobType(job.job_type),
        status=JobStatus(job.status),
        progress=job.progress,
        total_items=job.total_items,
        processed_items=job.processed_items,
        cost_usd=job.cost_usd,
        created_at=job.created_at.isoformat(),
        completed_at=job.completed_at.isoformat() if job.completed_at else None,
        error_message=job.error_message,
        result=parsed_result,
    )


@router.post(
    "/datasets/generate",
    response_model=JobCreatedResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Launch async synthetic dataset generation job",
)
async def launch_dataset_generation(
    payload: LaunchDatasetGenInput,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_async_db),
):
    """Enqueues an asynchronous synthetic dataset generation task and returns HTTP 202 instantly."""
    job_id = str(uuid.uuid4())

    job = EvaluationJob(
        id=job_id,
        job_type=JobType.DATASET_GENERATION.value,
        status=JobStatus.PENDING.value,
        total_items=payload.num_items,
        processed_items=0,
        progress=0,
        cost_usd=0.0,
    )
    db.add(job)
    await db.commit()

    # Schedule background worker execution
    background_tasks.add_task(
        run_dataset_generation_worker,
        job_id,
        payload.document_text,
        payload.source_name,
        payload.num_items,
        payload.mutation_probability,
    )

    return JobCreatedResponse(
        job_id=job_id,
        status=JobStatus.PENDING,
        message="Tâche de génération de dataset synthétique initialisée avec succès.",
    )
