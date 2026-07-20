"""Evol-Instruct Mutation Engine for Synthetic Dataset Generation.

Implements:
- Base QA pair generation from context chunks.
- Evol-Instruct mutations: Complexity, Multi-Hop reasoning, and Conversational rewrite.
"""

from typing import List, Tuple
from openai import AsyncOpenAI, APIError, RateLimitError, APIConnectionError
from pydantic import BaseModel, Field
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_random_exponential,
)

from dataset_generator.schemas import MutationType

# Retry helper for OpenAI API calls
retry_api_call = retry(
    reraise=True,
    stop=stop_after_attempt(4),
    wait=wait_random_exponential(min=1, max=10),
    retry=retry_if_exception_type((APIError, RateLimitError, APIConnectionError)),
)


# ---------------------------------------------------------------------------
# Pydantic Schemas for Structured Outputs
# ---------------------------------------------------------------------------


class BaseQA(BaseModel):
    """Structured output for base question & ground truth generation."""

    question: str = Field(
        ..., description="Direct, clear, and precise question based strictly on the provided context."
    )
    ground_truth: str = Field(
        ...,
        description="Comprehensive reference answer derived exclusively from the provided context.",
    )


class MutatedQA(BaseModel):
    """Structured output for an Evol-Instruct mutated question & ground truth."""

    mutated_question: str = Field(
        ..., description="The newly mutated, evolved question."
    )
    mutated_ground_truth: str = Field(
        ...,
        description="The updated reference ground truth answer corresponding to the mutated question.",
    )
    evolution_rationale: str = Field(
        ...,
        description="Clear rationale describing the transformation applied to the question.",
    )


# ---------------------------------------------------------------------------
# Prompt Templates
# ---------------------------------------------------------------------------

BASE_QA_PROMPT = (
    "Vous êtes un expert AI Engineer en génération de données synthétiques RAG.\n"
    "À partir du contexte ci-dessous, générez une question factuelle pertinente et sa réponse de référence (Ground Truth).\n"
    "La réponse doit s'appuyer STRICTEMENT et UNIQUEMENT sur le contexte fourni.\n\n"
    "Contexte:\n{context}"
)

MUTATION_COMPLEXITY_PROMPT = (
    "Vous êtes un agent de mutation Evol-Instruct. Votre rôle est de rendre une question plus complexe.\n"
    "Prenez la Question originale et son Contexte et réécrivez-la en ajoutant une contrainte, "
    "une condition spécifique ou un cas limite (ex: 'Si X est vérifié...', 'Quelles sont les exceptions si...').\n"
    "Fournissez également la réponse de référence mise à jour et votre justification (rationale).\n\n"
    "Contexte:\n{context}\n\n"
    "Question initiale:\n{original_question}\n\n"
    "Réponse initiale:\n{original_ground_truth}"
)

MUTATION_MULTI_HOP_PROMPT = (
    "Vous êtes un agent de mutation Evol-Instruct spécialisé dans le raisonnement multi-hop.\n"
    "À partir des DEUX contextes distincts ci-dessous, formulez une question complexe qui exige "
    "de combiner et recouper les informations des deux contextes pour pouvoir y répondre.\n"
    "Générez ensuite la réponse de référence complète (Ground Truth) et expliquez votre démarche.\n\n"
    "Contexte 1:\n{context_1}\n\n"
    "Contexte 2:\n{context_2}"
)

MUTATION_CONVERSATIONAL_PROMPT = (
    "Vous êtes un agent de mutation Evol-Instruct. Votre rôle est de rendre une question académique "
    "plus naturelle et conversationnelle, comme la poserait un utilisateur réel dans un chat.\n"
    "Rendez la question plus directe, concise, parfois informelle, sans altérer son sens fondamental.\n"
    "Mettez à jour la réponse de référence si besoin et expliquez votre adaptation.\n\n"
    "Contexte:\n{context}\n\n"
    "Question initiale:\n{original_question}\n\n"
    "Réponse initiale:\n{original_ground_truth}"
)


# ---------------------------------------------------------------------------
# Mutation Engine Implementation
# ---------------------------------------------------------------------------


class EvolInstructEngine:
    """Evol-Instruct Engine executing base QA generation and targeted mutations."""

    def __init__(self, model_name: str = "gpt-4o-mini"):
        self.model_name = model_name

    @retry_api_call
    async def generate_base_qa(
        self, client: AsyncOpenAI, context: str
    ) -> Tuple[BaseQA, int, int]:
        """Generate base question and ground truth from a single text chunk."""
        completion = await client.beta.chat.completions.parse(
            model=self.model_name,
            messages=[
                {"role": "user", "content": BASE_QA_PROMPT.format(context=context)}
            ],
            response_format=BaseQA,
            temperature=0.7,
        )
        usage = completion.usage
        p_tokens = usage.prompt_tokens if usage else 0
        c_tokens = usage.completion_tokens if usage else 0
        return completion.choices[0].message.parsed, p_tokens, c_tokens

    @retry_api_call
    async def mutate_complexity(
        self, client: AsyncOpenAI, context: str, question: str, ground_truth: str
    ) -> Tuple[MutatedQA, int, int]:
        """Apply Complexity mutation to add constraints or conditions to question."""
        completion = await client.beta.chat.completions.parse(
            model=self.model_name,
            messages=[
                {
                    "role": "user",
                    "content": MUTATION_COMPLEXITY_PROMPT.format(
                        context=context,
                        original_question=question,
                        original_ground_truth=ground_truth,
                    ),
                }
            ],
            response_format=MutatedQA,
            temperature=0.7,
        )
        usage = completion.usage
        p_tokens = usage.prompt_tokens if usage else 0
        c_tokens = usage.completion_tokens if usage else 0
        return completion.choices[0].message.parsed, p_tokens, c_tokens

    @retry_api_call
    async def mutate_multi_hop(
        self, client: AsyncOpenAI, context_1: str, context_2: str
    ) -> Tuple[MutatedQA, int, int]:
        """Apply Multi-Hop mutation to create a multi-chunk reasoning question."""
        completion = await client.beta.chat.completions.parse(
            model=self.model_name,
            messages=[
                {
                    "role": "user",
                    "content": MUTATION_MULTI_HOP_PROMPT.format(
                        context_1=context_1, context_2=context_2
                    ),
                }
            ],
            response_format=MutatedQA,
            temperature=0.7,
        )
        usage = completion.usage
        p_tokens = usage.prompt_tokens if usage else 0
        c_tokens = usage.completion_tokens if usage else 0
        return completion.choices[0].message.parsed, p_tokens, c_tokens

    @retry_api_call
    async def mutate_conversational(
        self, client: AsyncOpenAI, context: str, question: str, ground_truth: str
    ) -> Tuple[MutatedQA, int, int]:
        """Apply Conversational mutation to rewrite question in natural user language."""
        completion = await client.beta.chat.completions.parse(
            model=self.model_name,
            messages=[
                {
                    "role": "user",
                    "content": MUTATION_CONVERSATIONAL_PROMPT.format(
                        context=context,
                        original_question=question,
                        original_ground_truth=ground_truth,
                    ),
                }
            ],
            response_format=MutatedQA,
            temperature=0.7,
        )
        usage = completion.usage
        p_tokens = usage.prompt_tokens if usage else 0
        c_tokens = usage.completion_tokens if usage else 0
        return completion.choices[0].message.parsed, p_tokens, c_tokens
