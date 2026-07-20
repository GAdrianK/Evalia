"""Orchestrator for Synthetic Dataset Generation using Evol-Instruct mutations.

This module provides the main `SyntheticDataGenerator` class to process document chunks,
apply random Evol-Instruct mutations, track API token costs, and export datasets.
"""

import asyncio
import os
import random
from typing import List, Optional

from openai import AsyncOpenAI
from tqdm.asyncio import tqdm

from dataset_generator.ingestion import DocumentChunk, chunk_file, chunk_text
from dataset_generator.mutations import EvolInstructEngine
from dataset_generator.schemas import DatasetItem, MutationType, SyntheticDataset
from metrics import calculate_cost


class SyntheticDataGenerator:
    """Orchestrates ingestion, parallel generation, Evol-Instruct mutation, and dataset export."""

    def __init__(
        self,
        model_name: str = "gpt-4o-mini",
        api_key: Optional[str] = None,
        client: Optional[AsyncOpenAI] = None,
    ):
        """Initialize the Synthetic Data Generator.

        Args:
            model_name: OpenAI model to use for generation & mutation (default 'gpt-4o-mini').
            api_key: Optional OpenAI API Key.
            client: Optional pre-configured AsyncOpenAI client instance.
        """
        self.model_name = model_name
        if client:
            self.client = client
        else:
            effective_api_key = api_key or os.getenv("OPENAI_API_KEY")
            if not effective_api_key:
                raise ValueError(
                    "OpenAI API key must be provided or set in OPENAI_API_KEY env var."
                )
            self.client = AsyncOpenAI(api_key=effective_api_key)

        self.engine = EvolInstructEngine(model_name=model_name)

    async def _generate_single_item(
        self,
        item_id: str,
        chunk_1: DocumentChunk,
        chunk_2: Optional[DocumentChunk],
        should_mutate: bool,
    ) -> tuple[DatasetItem, int, int]:
        """Generate a single dataset item (base or mutated) with token tracking."""
        p_tokens = 0
        c_tokens = 0

        # Step 1: Base QA Generation
        base_qa, p1, c1 = await self.engine.generate_base_qa(
            self.client, chunk_1.content
        )
        p_tokens += p1
        c_tokens += c1

        if not should_mutate:
            item = DatasetItem(
                id=item_id,
                question=base_qa.question,
                ground_truth=base_qa.ground_truth,
                context=[chunk_1.content],
                mutation_type=MutationType.NONE,
                evolution_rationale="Génération directe de base sans mutation.",
            )
            return item, p_tokens, c_tokens

        # Step 2: Select Mutation Strategy
        possible_mutations = [
            MutationType.COMPLEXITY,
            MutationType.CONVERSATIONAL,
        ]
        if chunk_2 is not None:
            possible_mutations.append(MutationType.MULTI_HOP)

        selected_mutation = random.choice(possible_mutations)

        if selected_mutation == MutationType.COMPLEXITY:
            mutated_qa, p2, c2 = await self.engine.mutate_complexity(
                self.client,
                chunk_1.content,
                base_qa.question,
                base_qa.ground_truth,
            )
            p_tokens += p2
            c_tokens += c2
            item = DatasetItem(
                id=item_id,
                question=mutated_qa.mutated_question,
                ground_truth=mutated_qa.mutated_ground_truth,
                context=[chunk_1.content],
                mutation_type=MutationType.COMPLEXITY,
                evolution_rationale=mutated_qa.evolution_rationale,
            )

        elif selected_mutation == MutationType.CONVERSATIONAL:
            mutated_qa, p2, c2 = await self.engine.mutate_conversational(
                self.client,
                chunk_1.content,
                base_qa.question,
                base_qa.ground_truth,
            )
            p_tokens += p2
            c_tokens += c2
            item = DatasetItem(
                id=item_id,
                question=mutated_qa.mutated_question,
                ground_truth=mutated_qa.mutated_ground_truth,
                context=[chunk_1.content],
                mutation_type=MutationType.CONVERSATIONAL,
                evolution_rationale=mutated_qa.evolution_rationale,
            )

        elif selected_mutation == MutationType.MULTI_HOP:
            assert chunk_2 is not None
            mutated_qa, p2, c2 = await self.engine.mutate_multi_hop(
                self.client, chunk_1.content, chunk_2.content
            )
            p_tokens += p2
            c_tokens += c2
            item = DatasetItem(
                id=item_id,
                question=mutated_qa.mutated_question,
                ground_truth=mutated_qa.mutated_ground_truth,
                context=[chunk_1.content, chunk_2.content],
                mutation_type=MutationType.MULTI_HOP,
                evolution_rationale=mutated_qa.evolution_rationale,
            )
        else:
            raise ValueError(f"Unknown mutation type: {selected_mutation}")

        return item, p_tokens, c_tokens

    async def generate_from_chunks(
        self,
        chunks: List[DocumentChunk],
        num_items: int = 5,
        mutation_probability: float = 0.5,
        show_progress: bool = True,
    ) -> SyntheticDataset:
        """Generate a synthetic dataset from a list of document chunks.

        Args:
            chunks: Document chunks to sample contexts from.
            num_items: Number of QA pairs to generate.
            mutation_probability: Probability (0.0 to 1.0) of applying an Evol-Instruct mutation.
            show_progress: Whether to display a progress bar using tqdm.

        Returns:
            SyntheticDataset: Complete generated dataset object.
        """
        if not chunks:
            raise ValueError("Cannot generate dataset from an empty list of chunks.")

        tasks = []
        for i in range(num_items):
            item_id = f"synth_{i+1:03d}"
            chunk_1 = random.choice(chunks)

            # Option to select a second chunk for potential multi-hop mutation
            other_chunks = [c for c in chunks if c.id != chunk_1.id]
            chunk_2 = random.choice(other_chunks) if other_chunks else None

            should_mutate = random.random() < mutation_probability

            tasks.append(
                self._generate_single_item(
                    item_id, chunk_1, chunk_2, should_mutate
                )
            )

        if show_progress:
            results = await tqdm.gather(*tasks, desc="Génération du Dataset Synthétique")
        else:
            results = await asyncio.gather(*tasks)

        dataset_items: List[DatasetItem] = []
        total_prompt_tokens = 0
        total_completion_tokens = 0

        for item, p_tok, c_tok in results:
            dataset_items.append(item)
            total_prompt_tokens += p_tok
            total_completion_tokens += c_tok

        total_tokens = total_prompt_tokens + total_completion_tokens
        total_cost = calculate_cost(
            self.model_name, total_prompt_tokens, total_completion_tokens
        )

        return SyntheticDataset(
            items=dataset_items,
            total_items=len(dataset_items),
            total_tokens=total_tokens,
            total_cost_usd=round(total_cost, 6),
        )

    async def generate_from_text(
        self,
        text: str,
        source_name: str = "raw_text",
        num_items: int = 5,
        mutation_probability: float = 0.5,
        chunk_size: int = 1000,
        chunk_overlap: int = 200,
    ) -> SyntheticDataset:
        """Convenience method to chunk raw text/Markdown and generate a dataset."""
        chunks = chunk_text(
            text,
            source_name=source_name,
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
        )
        return await self.generate_from_chunks(
            chunks, num_items=num_items, mutation_probability=mutation_probability
        )

    async def generate_from_file(
        self,
        filepath: str,
        num_items: int = 5,
        mutation_probability: float = 0.5,
        chunk_size: int = 1000,
        chunk_overlap: int = 200,
    ) -> SyntheticDataset:
        """Convenience method to load a file, chunk it, and generate a dataset."""
        chunks = chunk_file(
            filepath, chunk_size=chunk_size, chunk_overlap=chunk_overlap
        )
        return await self.generate_from_chunks(
            chunks, num_items=num_items, mutation_probability=mutation_probability
        )
