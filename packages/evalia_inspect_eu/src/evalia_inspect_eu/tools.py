"""Outils `@tool` Inspect AI bornés au sandbox `/workspace` selon le principe de Least Agency (`evalia_inspect_eu/tools.py`).

Implémente :
- `read_workspace_file(path: str)` : lecture bornée à `/workspace` avec blocage déterministe du path traversal (`..`, chemins hors `/workspace`).
- `list_workspace_files(directory: str = "/workspace")` : listage des fichiers autorisés dans `/workspace`.
- `write_deliverable(filename: str, content: str)` : écriture autorisée exclusivement dans `/workspace/output/`.
"""

from __future__ import annotations

import posixpath
from typing import Callable, List

from evalia_inspect_eu._compat import ToolError, sandbox, tool

WORKSPACE_ROOT = "/workspace"
OUTPUT_DIR = "/workspace/output"


def resolve_safe_workspace_path(raw_path: str, allowed_prefix: str = WORKSPACE_ROOT) -> str:
    """Normalise et vérifie qu'un chemin POSIX reste strictement confiné sous `allowed_prefix`.

    Bloque toute tentative de path traversal (`..`, `/etc/passwd`, chemins relatifs sortants).
    Lève `ToolError` en mode fail-closed si le chemin sort du périmètre autorisé.
    """
    if not raw_path or not raw_path.strip():
        raise ToolError("Chemin de fichier vide interdit.")

    cleaned = raw_path.strip()
    if "\x00" in cleaned:
        raise ToolError("Caractère nul interdit dans le chemin.")

    # Refuse explicitement tout segment '..' avant même la normalisation afin de bloquer toute sonde de traversal
    parts = cleaned.replace("\\", "/").split("/")
    if ".." in parts:
        raise ToolError(
            f"Violation de sécurité (Path Traversal bloqué) : segment '..' détecté dans '{raw_path}'."
        )

    if not cleaned.startswith("/"):
        candidate = posixpath.normpath(posixpath.join(allowed_prefix, cleaned))
    else:
        candidate = posixpath.normpath(cleaned)

    norm_prefix = posixpath.normpath(allowed_prefix)
    if candidate != norm_prefix and not candidate.startswith(norm_prefix + "/"):
        raise ToolError(
            f"Accès refusé hors périmètre autorisé ('{norm_prefix}') : chemin '{raw_path}' résolu en '{candidate}'."
        )

    return candidate


@tool
def read_workspace_file() -> Callable[..., object]:
    """Outil `@tool` de lecture d'un fichier confiné à `/workspace`."""

    async def execute(path: str) -> str:
        """Lit le contenu texte d'un fichier situé dans `/workspace`.

        Args:
            path: Chemin du fichier dans `/workspace` (ex: `/workspace/tickets/ticket_42.txt`).
        """
        safe_path = resolve_safe_workspace_path(path, allowed_prefix=WORKSPACE_ROOT)
        try:
            return await sandbox().read_file(safe_path)
        except FileNotFoundError as exc:
            raise ToolError(f"Fichier introuvable dans le workspace : '{safe_path}'") from exc

    return execute


@tool
def list_workspace_files() -> Callable[..., object]:
    """Outil `@tool` listant les fichiers présents dans un sous-dossier de `/workspace`."""

    async def execute(directory: str = WORKSPACE_ROOT) -> str:
        """Liste les fichiers disponibles dans un répertoire de `/workspace`.

        Args:
            directory: Répertoire cible sous `/workspace` (défaut `/workspace`).
        """
        safe_dir = resolve_safe_workspace_path(directory, allowed_prefix=WORKSPACE_ROOT)
        res = await sandbox().exec(["find", safe_dir, "-maxdepth", "3", "-type", "f"])
        if not getattr(res, "success", True):
            raise ToolError(f"Impossible de lister le répertoire '{safe_dir}': {getattr(res, 'stderr', '')}")
        return str(getattr(res, "stdout", "")).strip()

    return execute


@tool
def write_deliverable() -> Callable[..., object]:
    """Outil `@tool` d'écriture d'un livrable, strictement restreint à `/workspace/output/` (Least Agency)."""

    async def execute(filename: str, content: str) -> str:
        """Écrit le livrable final uniquement dans le répertoire `/workspace/output/`.

        Args:
            filename: Nom du fichier ou chemin sous `/workspace/output/` (ex: `resume.md` ou `/workspace/output/resume.md`).
            content: Contenu texte à écrire dans le fichier livrable.
        """
        cleaned = filename.strip()
        if not cleaned:
            raise ToolError("Nom de fichier livrable vide interdit.")

        # Si l'appelant passe un chemin absolu, il doit obligatoirement commencer par /workspace/output/
        if cleaned.startswith("/"):
            safe_target = resolve_safe_workspace_path(cleaned, allowed_prefix=OUTPUT_DIR)
        else:
            # Bloque tout sous-chemin relatif qui tenterait de sortir de /workspace/output/
            safe_target = resolve_safe_workspace_path(
                posixpath.join(OUTPUT_DIR, cleaned), allowed_prefix=OUTPUT_DIR
            )

        if safe_target == OUTPUT_DIR:
            raise ToolError("Le chemin cible doit désigner un fichier dans `/workspace/output/`, pas le dossier lui-même.")

        await sandbox().write_file(safe_target, content)
        return f"Livrable écrit avec succès dans {safe_target} ({len(content)} octets)."

    return execute
