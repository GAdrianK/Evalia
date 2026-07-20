"""Metrics implementation for the LLM-as-a-Judge Evaluation Engine.

This module provides:
- Base abstract class `BaseMetric`.
- Concrete `FaithfulnessMetric` (Context fidelity / Anti-hallucination).
- Concrete `AnswerRelevanceMetric` (Semantic similarity via retro-generated questions).
- Resilient retry handlers using `tenacity`.
- Accurate token and cost calculation.
"""

from abc import ABC, abstractmethod
import time
from typing import Dict, List, Tuple

import numpy as np
from openai import AsyncOpenAI, APIError, RateLimitError, APIConnectionError
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_random_exponential,
)

from schemas import (
    EvaluationInput,
    MetricResult,
    RetroGeneratedQuestions,
    StatementDecomposition,
    StatementsVerificationResult,
)


# ---------------------------------------------------------------------------
# Pricing Constants (USD per 1K tokens)
# ---------------------------------------------------------------------------
PRICING_CATALOG: Dict[str, Dict[str, float]] = {
    "gpt-4o": {
        "input": 2.50 / 1_000_000,
        "output": 10.00 / 1_000_000,
    },
    "gpt-4o-mini": {
        "input": 0.15 / 1_000_000,
        "output": 0.60 / 1_000_000,
    },
    "text-embedding-3-small": {
        "input": 0.02 / 1_000_000,
        "output": 0.0,
    },
}


def calculate_cost(
    model: str, prompt_tokens: int, completion_tokens: int = 0
) -> float:
    """Calculate monetary cost in USD based on model pricing catalog.

    Args:
        model: OpenAI model name (e.g., 'gpt-4o-mini').
        prompt_tokens: Number of prompt/input tokens.
        completion_tokens: Number of completion/output tokens.

    Returns:
        float: Estimated cost in USD.
    """
    pricing = PRICING_CATALOG.get(
        model, PRICING_CATALOG["gpt-4o-mini"]
    )
    return (prompt_tokens * pricing["input"]) + (completion_tokens * pricing["output"])


def cosine_similarity(vec_a: np.ndarray, vec_b: np.ndarray) -> float:
    """Compute cosine similarity between two 1D vectors.

    Args:
        vec_a: First vector array.
        vec_b: Second vector array.

    Returns:
        float: Cosine similarity score bounded between -1.0 and 1.0.
    """
    norm_a = np.linalg.norm(vec_a)
    norm_b = np.linalg.norm(vec_b)
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return float(np.dot(vec_a, vec_b) / (norm_a * norm_b))


# Retry configuration for API calls using tenacity
retry_api_call = retry(
    reraise=True,
    stop=stop_after_attempt(4),
    wait=wait_random_exponential(min=1, max=10),
    retry=retry_if_exception_type((APIError, RateLimitError, APIConnectionError)),
)


# ---------------------------------------------------------------------------
# Abstract Base Metric
# ---------------------------------------------------------------------------


class BaseMetric(ABC):
    """Abstract Base Class for all LLM evaluation metrics."""

    def __init__(self, name: str, model_name: str = "gpt-4o-mini"):
        """Initialize the base metric.

        Args:
            name: Human-readable metric name.
            model_name: OpenAI model to use for judgment tasks.
        """
        self.name = name
        self.model_name = model_name

    @abstractmethod
    async def evaluate(
        self, input_data: EvaluationInput, client: AsyncOpenAI
    ) -> MetricResult:
        """Evaluate the input RAG Triplet and return a detailed MetricResult.

        Args:
            input_data: The RAG Triplet under evaluation.
            client: AsyncOpenAI client instance.

        Returns:
            MetricResult: Evaluation result containing score, reasoning, tokens, cost, latency.
        """
        pass


# ---------------------------------------------------------------------------
# Faithfulness Metric (Anti-Hallucination)
# ---------------------------------------------------------------------------


class FaithfulnessMetric(BaseMetric):
    """Faithfulness Metric: Measures context fidelity / anti-hallucination.

    Methodology:
    1. Statement Extraction: Decomposes the Generated Answer into atomic statements.
    2. Context Verification: Verifies each statement against the Provided Context (Yes/No).
    3. Score Calculation: (Verified Statements) / (Total Statements).
    """

    STATEMENT_DECOMPOSITION_PROMPT = (
        "Vous êtes un expert LLMops en évaluation de RAG. Votre tâche consiste à "
        "décomposer la Réponse fournie en une liste de déclarations (statements) atomiques, "
        "indépendantes et factuelles. Chaque déclaration doit exprimer une idée unique.\n\n"
        "Réponse à analyser:\n{answer}"
    )

    STATEMENT_VERIFICATION_PROMPT = (
        "Vous êtes un juge impartial d'évaluation RAG. Pour chaque déclaration ci-dessous, "
        "déterminez si elle peut être DIRECTEMENT ET EXPLICITEMENT déduite du Contexte fourni.\n"
        "Ne faites aucune supposition et n'utilisez pas de connaissances externes.\n\n"
        "Contexte:\n{context}\n\n"
        "Déclarations à vérifier:\n{statements}"
    )

    def __init__(self, model_name: str = "gpt-4o-mini"):
        super().__init__(name="faithfulness", model_name=model_name)

    @retry_api_call
    async def _extract_statements(
        self, client: AsyncOpenAI, answer: str
    ) -> Tuple[StatementDecomposition, int, int]:
        """Extract atomic statements from the answer using structured outputs."""
        completion = await client.beta.chat.completions.parse(
            model=self.model_name,
            messages=[
                {
                    "role": "user",
                    "content": self.STATEMENT_DECOMPOSITION_PROMPT.format(
                        answer=answer
                    ),
                }
            ],
            response_format=StatementDecomposition,
            temperature=0.0,
        )
        usage = completion.usage
        prompt_tokens = usage.prompt_tokens if usage else 0
        completion_tokens = usage.completion_tokens if usage else 0
        return completion.choices[0].message.parsed, prompt_tokens, completion_tokens

    @retry_api_call
    async def _verify_statements(
        self, client: AsyncOpenAI, context: str, statements: List[str]
    ) -> Tuple[StatementsVerificationResult, int, int]:
        """Verify atomic statements against context using structured outputs."""
        formatted_statements = "\n".join(f"- {s}" for s in statements)
        completion = await client.beta.chat.completions.parse(
            model=self.model_name,
            messages=[
                {
                    "role": "user",
                    "content": self.STATEMENT_VERIFICATION_PROMPT.format(
                        context=context, statements=formatted_statements
                    ),
                }
            ],
            response_format=StatementsVerificationResult,
            temperature=0.0,
        )
        usage = completion.usage
        prompt_tokens = usage.prompt_tokens if usage else 0
        completion_tokens = usage.completion_tokens if usage else 0
        return completion.choices[0].message.parsed, prompt_tokens, completion_tokens

    async def evaluate(
        self, input_data: EvaluationInput, client: AsyncOpenAI
    ) -> MetricResult:
        """Execute Faithfulness evaluation pipeline."""
        start_time = time.perf_counter()
        total_prompt_tokens = 0
        total_completion_tokens = 0

        # Step 1: Decompose Answer into Atomic Statements
        decomp_result, p1, c1 = await self._extract_statements(
            client, input_data.answer
        )
        total_prompt_tokens += p1
        total_completion_tokens += c1

        statements = decomp_result.statements
        if not statements:
            # Handle edge case where answer contains no factual statements
            latency = time.perf_counter() - start_time
            cost = calculate_cost(
                self.model_name, total_prompt_tokens, total_completion_tokens
            )
            return MetricResult(
                name=self.name,
                score=1.0,
                reasoning={"statements": [], "verdicts": []},
                latency_seconds=round(latency, 4),
                prompt_tokens=total_prompt_tokens,
                completion_tokens=total_completion_tokens,
                total_tokens=total_prompt_tokens + total_completion_tokens,
                estimated_cost_usd=round(cost, 6),
            )

        # Step 2: Verify each Statement against Context
        verification_result, p2, c2 = await self._verify_statements(
            client, input_data.joined_context, statements
        )
        total_prompt_tokens += p2
        total_completion_tokens += c2

        verdicts = verification_result.verdicts

        # Step 3: Compute Score = (Supported Statements) / (Total Statements)
        supported_count = sum(1 for v in verdicts if v.verdict)
        total_count = len(verdicts)
        score = supported_count / total_count if total_count > 0 else 1.0

        latency = time.perf_counter() - start_time
        cost = calculate_cost(
            self.model_name, total_prompt_tokens, total_completion_tokens
        )

        return MetricResult(
            name=self.name,
            score=round(score, 4),
            reasoning={
                "extracted_statements": statements,
                "verdicts": [v.model_dump() for v in verdicts],
                "supported_statements_count": supported_count,
                "total_statements_count": total_count,
            },
            latency_seconds=round(latency, 4),
            prompt_tokens=total_prompt_tokens,
            completion_tokens=total_completion_tokens,
            total_tokens=total_prompt_tokens + total_completion_tokens,
            estimated_cost_usd=round(cost, 6),
        )


# ---------------------------------------------------------------------------
# Answer Relevance Metric
# ---------------------------------------------------------------------------


class AnswerRelevanceMetric(BaseMetric):
    """Answer Relevance Metric: Measures alignment between generated answer and question.

    Methodology:
    1. Retro-generation: LLM generates 3 hypothetical questions based ONLY on the generated answer.
    2. Semantic Embeddings: Computes text embeddings for the original question and the 3 retro-generated questions.
    3. Cosine Similarity: Calculates similarity scores and returns the mean average score.
    """

    RETRO_GENERATE_PROMPT = (
        "Vous êtes un expert LLMops en évaluation RAG. En vous basant UNIQUEMENT sur la Réponse "
        "fournie ci-dessous, formulez exactement 3 questions distinctes auxquelles cette réponse pourrait directement répondre.\n\n"
        "Réponse générée:\n{answer}"
    )

    def __init__(
        self,
        judge_model_name: str = "gpt-4o-mini",
        embedding_model_name: str = "text-embedding-3-small",
    ):
        super().__init__(name="answer_relevance", model_name=judge_model_name)
        self.embedding_model_name = embedding_model_name

    @retry_api_call
    async def _retro_generate_questions(
        self, client: AsyncOpenAI, answer: str
    ) -> Tuple[RetroGeneratedQuestions, int, int]:
        """Retro-generate 3 candidate questions from answer using structured output."""
        completion = await client.beta.chat.completions.parse(
            model=self.model_name,
            messages=[
                {
                    "role": "user",
                    "content": self.RETRO_GENERATE_PROMPT.format(answer=answer),
                }
            ],
            response_format=RetroGeneratedQuestions,
            temperature=0.0,
        )
        usage = completion.usage
        prompt_tokens = usage.prompt_tokens if usage else 0
        completion_tokens = usage.completion_tokens if usage else 0
        return completion.choices[0].message.parsed, prompt_tokens, completion_tokens

    @retry_api_call
    async def _get_embeddings(
        self, client: AsyncOpenAI, texts: List[str]
    ) -> Tuple[List[List[float]], int]:
        """Fetch embeddings for a list of text strings."""
        response = await client.embeddings.create(
            model=self.embedding_model_name, input=texts
        )
        prompt_tokens = response.usage.prompt_tokens if response.usage else 0
        embeddings = [data.embedding for data in response.data]
        return embeddings, prompt_tokens

    async def evaluate(
        self, input_data: EvaluationInput, client: AsyncOpenAI
    ) -> MetricResult:
        """Execute Answer Relevance evaluation pipeline."""
        start_time = time.perf_counter()
        total_prompt_tokens = 0
        total_completion_tokens = 0
        total_cost = 0.0

        # Step 1: Retro-generate 3 questions based only on Answer
        retro_result, p1, c1 = await self._retro_generate_questions(
            client, input_data.answer
        )
        total_prompt_tokens += p1
        total_completion_tokens += c1
        total_cost += calculate_cost(self.model_name, p1, c1)

        gen_questions = retro_result.questions

        # Step 2: Obtain embeddings for [Original Question] + [3 Generated Questions]
        all_texts = [input_data.question] + gen_questions
        embeddings, emb_prompt_tokens = await self._get_embeddings(client, all_texts)
        total_prompt_tokens += emb_prompt_tokens
        total_cost += calculate_cost(
            self.embedding_model_name, emb_prompt_tokens, completion_tokens=0
        )

        orig_q_vector = np.array(embeddings[0])
        gen_q_vectors = [np.array(e) for e in embeddings[1:]]

        # Step 3: Compute Cosine Similarities & Mean Score
        similarities: List[float] = []
        similarity_details = []
        for i, gen_q in enumerate(gen_questions):
            sim = cosine_similarity(orig_q_vector, gen_q_vectors[i])
            # Clamp cosine similarity to [0.0, 1.0] for quality score bounds
            clamped_sim = max(0.0, min(1.0, sim))
            similarities.append(clamped_sim)
            similarity_details.append(
                {"generated_question": gen_q, "cosine_similarity": round(clamped_sim, 4)}
            )

        mean_score = float(np.mean(similarities)) if similarities else 0.0
        latency = time.perf_counter() - start_time

        return MetricResult(
            name=self.name,
            score=round(mean_score, 4),
            reasoning={
                "original_question": input_data.question,
                "retro_generated_questions": similarity_details,
                "mean_cosine_similarity": round(mean_score, 4),
            },
            latency_seconds=round(latency, 4),
            prompt_tokens=total_prompt_tokens,
            completion_tokens=total_completion_tokens,
            total_tokens=total_prompt_tokens + total_completion_tokens,
            estimated_cost_usd=round(total_cost, 6),
        )
