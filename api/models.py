"""SQLAlchemy models for tracking background evaluation and dataset generation jobs."""

from datetime import datetime
from enum import Enum
from sqlalchemy import Column, DateTime, Float, Integer, String, Text
from api.database import Base


class JobStatus(str, Enum):
    """Execution status for background jobs."""

    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class JobType(str, Enum):
    """Supported background job types."""

    EVALUATION = "EVALUATION"
    DATASET_GENERATION = "DATASET_GENERATION"


class EvaluationJob(Base):
    """Database record tracking a background evaluation or dataset generation job."""

    __tablename__ = "evaluation_jobs"

    id = Column(String(36), primary_key=True, index=True)
    job_type = Column(String(32), nullable=False, default=JobType.EVALUATION.value)
    status = Column(String(20), nullable=False, default=JobStatus.PENDING.value)
    progress = Column(Integer, default=0, nullable=False)  # Percentage 0-100
    total_items = Column(Integer, default=0, nullable=False)
    processed_items = Column(Integer, default=0, nullable=False)
    cost_usd = Column(Float, default=0.0, nullable=False)
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    completed_at = Column(DateTime, nullable=True)
    result_json = Column(Text, nullable=True)

    def __repr__(self) -> str:
        return f"<EvaluationJob id={self.id} status={self.status} progress={self.progress}%>"
