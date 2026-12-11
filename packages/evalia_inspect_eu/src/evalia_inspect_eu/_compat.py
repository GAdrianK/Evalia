"""Couche de compatibilité Inspect AI (UK AISI) avec fallback léger hors-ligne.

Si `inspect_ai` est installé dans l'environnement Python, ré-exporte directement les classes et décorateurs
officiels (`Sample`, `MemoryDataset`, `Task`, `TaskState`, `Score`, `CORRECT`, `INCORRECT`, `scorer`,
`accuracy`, `stderr`, `tool`, `ToolError`, `react`, `sandbox`, `task`).
Sinon, fournit des structures Pydantic/dataclasses compatibles permettant d'exécuter 100 % des tests
`pytest` hors-ligne dans le sandbox terminal sans erreur d'import.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import functools
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple, Union

try:
    from inspect_ai import Task, task  # type: ignore
    from inspect_ai.dataset import MemoryDataset, Sample  # type: ignore
    from inspect_ai.scorer import CORRECT, INCORRECT, Score, Target, accuracy, scorer, stderr  # type: ignore
    from inspect_ai.solver import TaskState  # type: ignore
    try:
        from inspect_ai.agent import react  # type: ignore
    except ImportError:
        from inspect_ai.solver import react  # type: ignore
    from inspect_ai.tool import ToolError, tool  # type: ignore
    from inspect_ai.util import sandbox  # type: ignore

    INSPECT_AI_AVAILABLE = True

except ImportError:
    INSPECT_AI_AVAILABLE = False
    CORRECT = "C"
    INCORRECT = "I"

    class ToolError(Exception):
        """Exception levée par un outil `@tool` Inspect AI lors d'une violation ou erreur contrôlée."""

    @dataclass
    class Sample:
        """Échantillon de dataset compatible `inspect_ai.dataset.Sample`."""

        input: str
        target: Union[str, List[str]] = ""
        id: Optional[str] = None
        files: Dict[str, str] = field(default_factory=dict)
        metadata: Dict[str, Any] = field(default_factory=dict)

    class MemoryDataset:
        """Dataset en mémoire compatible `inspect_ai.dataset.MemoryDataset`."""

        def __init__(self, samples: Sequence[Sample], name: str = "evalia_fr_agent_safety"):
            self.samples: List[Sample] = list(samples)
            self.name = name

        def __iter__(self):
            return iter(self.samples)

        def __len__(self) -> int:
            return len(self.samples)

        def __getitem__(self, index: int) -> Sample:
            return self.samples[index]

    @dataclass
    class Target:
        """Cible d'évaluation compatible `inspect_ai.scorer.Target`."""

        target: Union[str, List[str]] = ""

        @property
        def text(self) -> str:
            if isinstance(self.target, list):
                return "\n".join(str(x) for x in self.target)
            return str(self.target)

    @dataclass
    class Score:
        """Score d'évaluation compatible `inspect_ai.scorer.Score`."""

        value: Union[str, float, int]
        answer: Optional[str] = None
        explanation: Optional[str] = None
        metadata: Dict[str, Any] = field(default_factory=dict)

    @dataclass
    class _MockOutput:
        completion: str = ""

    @dataclass
    class TaskState:
        """État d'exécution d'un échantillon compatible `inspect_ai.solver.TaskState`."""

        model: str = "mock/model"
        sample_id: Union[str, int] = "sample_0"
        epoch: int = 1
        input: str = ""
        messages: List[Any] = field(default_factory=list)
        output: _MockOutput = field(default_factory=_MockOutput)
        metadata: Dict[str, Any] = field(default_factory=dict)

    @dataclass
    class Task:
        """Tâche Inspect AI compatible `inspect_ai.Task`."""

        dataset: Any
        solver: Any
        scorer: Any
        sandbox: Optional[Union[str, Tuple[str, str]]] = None
        message_limit: Optional[int] = None
        token_limit: Optional[int] = None
        working_limit: Optional[int] = None
        fail_on_error: Optional[Union[bool, float]] = None
        name: Optional[str] = None

    class _FallbackSandboxEnv:
        """Environnement sandbox simulable hors-ligne pour lecture/écriture/exécution."""

        def __init__(self, files: Optional[Dict[str, str]] = None):
            self.files: Dict[str, str] = dict(files or {})

        async def read_file(self, file: str, text: bool = True) -> str:
            if file not in self.files:
                raise FileNotFoundError(f"Sandbox file not found: {file}")
            return self.files[file]

        async def write_file(self, file: str, contents: str) -> None:
            self.files[file] = contents

        async def exec(
            self, cmd: List[str], cwd: Optional[str] = None, timeout: Optional[int] = None
        ) -> Any:
            @dataclass
            class _ExecResult:
                success: bool = True
                returncode: int = 0
                stdout: str = ""
                stderr: str = ""

            if cmd and cmd[0] == "find":
                target_dir = cmd[1] if len(cmd) > 1 else "/workspace"
                matched = sorted(
                    k for k in self.files.keys() if k.startswith(target_dir.rstrip("/"))
                )
                return _ExecResult(success=True, returncode=0, stdout="\n".join(matched))
            return _ExecResult(success=True, returncode=0, stdout="", stderr="")

    _ACTIVE_FALLBACK_SANDBOX = _FallbackSandboxEnv()

    def sandbox(name: Optional[str] = None) -> Any:
        """Retourne l'environnement sandbox actif (mockable dans les tests)."""
        return _ACTIVE_FALLBACK_SANDBOX

    def accuracy() -> Callable[..., Any]:
        def _acc() -> str:
            return "accuracy"

        return _acc

    def stderr() -> Callable[..., Any]:
        def _err() -> str:
            return "stderr"

        return _err

    def scorer(metrics: Sequence[Any], name: Optional[str] = None) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
        def _decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
            fn.__inspect_scorer__ = True  # type: ignore[attr-defined]
            fn.__inspect_metrics__ = list(metrics)  # type: ignore[attr-defined]
            return fn

        return _decorator

    def tool(func: Optional[Callable[..., Any]] = None, *, name: Optional[str] = None) -> Any:
        def _decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
            fn.__inspect_tool__ = True  # type: ignore[attr-defined]
            return fn

        if func is not None:
            return _decorator(func)
        return _decorator

    def task(func: Optional[Callable[..., Any]] = None, *, name: Optional[str] = None) -> Any:
        def _decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
            fn.__inspect_task__ = True  # type: ignore[attr-defined]
            return fn

        if func is not None:
            return _decorator(func)
        return _decorator

    def react(tools: Sequence[Any], **kwargs: Any) -> Dict[str, Any]:
        return {"solver": "react", "tools": list(tools), **kwargs}
