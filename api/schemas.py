"""Pydantic v2 schemas for API requests, status responses, and job payloads."""

from datetime import datetime
from typing import Any, List, Optional
from pydantic import BaseModel, Field

from api.models import JobStatus, JobType
from schemas import EvaluationInput


class LaunchEvaluationInput(BaseModel):
    """Payload to request async evaluation of one or multiple RAG Triplets."""

    items: List[EvaluationInput] = Field(
        ...,
        min_items=1,
        description="List of RAG Triplets (Question, Context, Answer) to evaluate.",
    )


class LaunchDatasetGenInput(BaseModel):
    """Payload to request async synthetic dataset generation."""

    document_text: str = Field(
        ..., description="Raw text or Markdown document content to chunk and generate from."
    )
    source_name: str = Field(
        default="document.md", description="Document source name label."
    )
    num_items: int = Field(
        default=5, ge=1, le=50, description="Number of synthetic items to generate."
    )
    mutation_probability: float = Field(
        default=0.5, ge=0.0, le=1.0, description="Evol-Instruct mutation probability."
    )


class JobCreatedResponse(BaseModel):
    """Response returned immediately upon HTTP 202 job creation."""

    job_id: str = Field(..., description="Unique job identifier.")
    status: JobStatus = Field(..., description="Initial job status (PENDING).")
    message: str = Field(..., description="User message.")


class JobStatusResponse(BaseModel):
    """Response returned when polling job status."""

    job_id: str = Field(..., description="Unique job identifier.")
    job_type: JobType = Field(..., description="Job classification type.")
    status: JobStatus = Field(..., description="Current status.")
    progress: int = Field(..., ge=0, le=100, description="Progress percentage (0-100).")
    total_items: int = Field(..., description="Total items to process.")
    processed_items: int = Field(..., description="Items processed so far.")
    cost_usd: float = Field(..., description="Accumulated API cost in USD.")
    created_at: str = Field(..., description="ISO timestamp of creation.")
    completed_at: Optional[str] = Field(None, description="ISO timestamp of completion.")
    error_message: Optional[str] = Field(None, description="Error message if failed.")
    result: Optional[Any] = Field(None, description="Parsed JSON results if COMPLETED.")
