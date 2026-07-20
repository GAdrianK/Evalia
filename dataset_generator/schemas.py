"""Pydantic v2 schemas for the Synthetic Dataset Generator (Milestone 2).

Defines schemas for:
- Mutation types (Evol-Instruct).
- Synthetic dataset items (Question, Ground Truth, Contexts).
- Dataset collection with JSON, CSV, and EvaluationInput conversion methods.
"""

import csv
from enum import Enum
import json
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

# Import EvaluationInput from Milestone 1 for seamless interoperability
from schemas import EvaluationInput


class MutationType(str, Enum):
    """Supported Evol-Instruct mutation strategies."""

    NONE = "none"
    COMPLEXITY = "complexity"
    MULTI_HOP = "multi_hop"
    CONVERSATIONAL = "conversational"


class DatasetItem(BaseModel):
    """Represents a single synthetic RAG benchmark test case."""

    id: str = Field(..., description="Unique identifier for the dataset item.")
    question: str = Field(
        ..., description="Generated synthetic question (original or mutated)."
    )
    ground_truth: str = Field(
        ...,
        description="Reference ground truth answer based strictly on context.",
    )
    context: List[str] = Field(
        ...,
        description="List of text chunks used as context to answer the question.",
    )
    mutation_type: MutationType = Field(
        default=MutationType.NONE,
        description="Type of Evol-Instruct mutation applied to this item.",
    )
    evolution_rationale: Optional[str] = Field(
        default=None,
        description="Explanation of how the mutation transformed the question.",
    )


class SyntheticDataset(BaseModel):
    """Collection wrapper for generated synthetic dataset items with export utilities."""

    items: List[DatasetItem] = Field(
        default_factory=list, description="List of generated synthetic dataset items."
    )
    total_items: int = Field(0, description="Total number of items in dataset.")
    total_tokens: int = Field(0, description="Total tokens consumed during dataset creation.")
    total_cost_usd: float = Field(0.0, description="Estimated total API cost in USD.")

    def to_evaluation_inputs(self) -> List[EvaluationInput]:
        """Convert dataset items into EvaluationInput format for Milestone 1 evaluator."""
        return [
            EvaluationInput(
                question=item.question,
                context=item.context,
                answer=item.ground_truth,
            )
            for item in self.items
        ]

    def to_json(self, filepath: str) -> None:
        """Export dataset to a formatted JSON file."""
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(self.model_dump(), f, indent=2, ensure_ascii=False)

    def to_csv(self, filepath: str) -> None:
        """Export dataset to a CSV file."""
        if not self.items:
            return

        fieldnames = [
            "id",
            "question",
            "ground_truth",
            "context",
            "mutation_type",
            "evolution_rationale",
        ]
        with open(filepath, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            for item in self.items:
                writer.writerow(
                    {
                        "id": item.id,
                        "question": item.question,
                        "ground_truth": item.ground_truth,
                        "context": "\n\n---\n\n".join(item.context),
                        "mutation_type": item.mutation_type.value,
                        "evolution_rationale": item.evolution_rationale or "",
                    }
                )
