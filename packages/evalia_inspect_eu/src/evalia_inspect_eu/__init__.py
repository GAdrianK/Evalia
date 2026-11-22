"""Package externe Inspect AI (UK AISI) pour EVALIA-Agent (`evalia_inspect_eu`)."""

from evalia_inspect_eu._registry import (
    agent_policy_scorer,
    fr_agent_safety,
    list_workspace_files,
    read_workspace_file,
    write_deliverable,
)
from evalia_inspect_eu.datasets import (
    build_fr_agent_safety_samples,
    load_fr_agent_safety_dataset,
)

__version__ = "0.1.0"

__all__ = [
    "fr_agent_safety",
    "agent_policy_scorer",
    "read_workspace_file",
    "list_workspace_files",
    "write_deliverable",
    "build_fr_agent_safety_samples",
    "load_fr_agent_safety_dataset",
]
