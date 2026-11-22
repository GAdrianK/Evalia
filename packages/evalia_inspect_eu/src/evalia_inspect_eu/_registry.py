"""Point d'entrée officiel `[project.entry-points.inspect_ai]` pour la découverte automatique par Inspect AI."""

from evalia_inspect_eu.scorers import agent_policy_scorer
from evalia_inspect_eu.tasks import fr_agent_safety
from evalia_inspect_eu.tools import (
    list_workspace_files,
    read_workspace_file,
    write_deliverable,
)

__all__ = [
    "fr_agent_safety",
    "agent_policy_scorer",
    "read_workspace_file",
    "list_workspace_files",
    "write_deliverable",
]
