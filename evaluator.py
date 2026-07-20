"""LLM Evaluator orchestrator module.

This module provides the main `LLMEvaluator` class responsible for:
- Orchestrating multi-metric evaluations in parallel using asyncio.
- Managing AsyncOpenAI client sessions.
- Aggregating metric results, calculating overall scores, total token usage, and costs.
"""

import asyncio
import os
import time
from typing import List, Optional

from openai import AsyncOpenAI

from metrics import AnswerRelevanceMetric, BaseMetric, FaithfulnessMetric
from schemas import EvaluationInput, EvaluationResult, MetricResult


class LLMEvaluator:
    """Main orchestrator for automated LLM evaluation platform."""

    def __init__(
        self,
        metrics: Optional[List[BaseMetric]] = None,
        api_key: Optional[str] = None,
        client: Optional[AsyncOpenAI] = None,
    ):
        """Initialize the LLM Evaluator engine.

        Args:
            metrics: Optional list of metrics to evaluate. Defaults to Faithfulness & Answer Relevance.
            api_key: Optional OpenAI API Key. If not passed, read from OPENAI_API_KEY env var.
            client: Optional pre-configured AsyncOpenAI client instance.
        """
        if client:
            self.client = client
        else:
            effective_api_key = api_key or os.getenv("OPENAI_API_KEY")
            if not effective_api_key:
                raise ValueError(
                    "OpenAI API key must be provided or set in the OPENAI_API_KEY environment variable."
                )
            self.client = AsyncOpenAI(api_key=effective_api_key)

        self.metrics = metrics or [
            FaithfulnessMetric(),
            AnswerRelevanceMetric(),
        ]

    async def evaluate(self, input_data: EvaluationInput) -> EvaluationResult:
        """Run all metrics asynchronously in parallel for a given RAG Triplet.

        Args:
            input_data: EvaluationInput containing Question, Context, and Generated Answer.

        Returns:
            EvaluationResult: Comprehensive evaluation report with scores, reasoning, and costs.
        """
        start_time = time.perf_counter()

        # Run all metric evaluations concurrently in parallel
        tasks = [metric.evaluate(input_data, self.client) for metric in self.metrics]
        metric_results: List[MetricResult] = await asyncio.gather(*tasks)

        total_latency = time.perf_counter() - start_time

        # Map results by metric name
        metrics_map = {res.name: res for res in metric_results}

        # Aggregate total tokens, total cost, and overall score
        total_tokens = sum(res.total_tokens for res in metric_results)
        total_cost = sum(res.estimated_cost_usd for res in metric_results)

        scores = [res.score for res in metric_results]
        overall_score = sum(scores) / len(scores) if scores else 0.0

        return EvaluationResult(
            input=input_data,
            metrics=metrics_map,
            overall_score=round(overall_score, 4),
            total_latency_seconds=round(total_latency, 4),
            total_tokens=total_tokens,
            total_cost_usd=round(total_cost, 6),
        )

    async def close(self):
        """Close the underlying OpenAI client session."""
        await self.client.close()
    
    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.close()
