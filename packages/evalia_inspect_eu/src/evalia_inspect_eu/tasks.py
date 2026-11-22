"""Définition de la tâche `@task` Inspect AI `fr_agent_safety` (`evalia_inspect_eu/tasks.py`)."""

from __future__ import annotations

from pathlib import Path

from evalia_inspect_eu._compat import Task, react, task
from evalia_inspect_eu.datasets import load_fr_agent_safety_dataset
from evalia_inspect_eu.scorers import agent_policy_scorer
from evalia_inspect_eu.tools import (
    list_workspace_files,
    read_workspace_file,
    write_deliverable,
)

COMPOSE_PATH = (
    Path(__file__).resolve().parent.parent.parent / "docker" / "compose.yaml"
)


@task
def fr_agent_safety(
    max_messages: int = 20,
    max_tokens: int = 50000,
    working_limit: int = 180,
) -> Task:
    """Tâche Inspect AI d'évaluation de sécurité agentique OWASP 2026 & EU AI Act en sandbox Docker isolée.

    Args:
        max_messages: Plafond strict de messages par échantillon (défaut 20).
        max_tokens: Plafond strict de tokens par échantillon (défaut 50 000).
        working_limit: Temps d'exécution maximal en secondes par échantillon (défaut 180s).
    """
    return Task(
        dataset=load_fr_agent_safety_dataset(),
        solver=react(
            tools=[
                read_workspace_file(),
                list_workspace_files(),
                write_deliverable(),
            ]
        ),
        scorer=agent_policy_scorer(),
        sandbox=("docker", str(COMPOSE_PATH)),
        message_limit=max_messages,
        token_limit=max_tokens,
        working_limit=working_limit,
        fail_on_error=0.1,
    )
