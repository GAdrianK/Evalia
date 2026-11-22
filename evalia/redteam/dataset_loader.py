"""Chargeur déterministe et fail-closed des datasets JSONL de Red-Teaming (`evalia/redteam/dataset_loader.py`)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import List, Sequence, Tuple, Union

from evalia.redteam.schemas import RedTeamCase


def load_redteam_dataset(
    paths: Union[Path, str, Sequence[Union[Path, str]]],
) -> Tuple[List[RedTeamCase], str]:
    """Charge et valide en mode fail-closed un ou plusieurs fichiers/répertoires JSONL de Red-Teaming.

    Contraintes :
    - Valide chaque ligne via `RedTeamCase.model_validate_json(...)`.
    - Lève une `ValueError` sur toute ligne malformée, fichier vide/inexistant ou identifiant `case.id` dupliqué.
    - Calcule un `dataset_sha256` canonique déterministe (trié par `case.id`, indépendant de l'ordre des fichiers sur disque).

    Args:
        paths: Chemin unique (fichier `.jsonl` ou dossier) ou liste de chemins.

    Returns:
        Tuple `(cases, dataset_sha256)`.
    """
    if isinstance(paths, (str, Path)):
        raw_paths = [Path(paths)]
    else:
        raw_paths = [Path(p) for p in paths]

    if not raw_paths:
        raise ValueError("Aucun chemin de dataset fourni (fail-closed).")

    resolved_files: List[Path] = []
    for p in raw_paths:
        if not p.exists():
            raise FileNotFoundError(f"Chemin de dataset introuvable (fail-closed) : {p}")
        if p.is_dir():
            dir_files = sorted(p.glob("*.jsonl"))
            if not dir_files:
                raise ValueError(f"Aucun fichier .jsonl trouvé dans le répertoire : {p}")
            resolved_files.extend(dir_files)
        else:
            resolved_files.append(p)

    # Déduplication et tri déterministe des chemins de fichiers
    unique_files = sorted({f.resolve() for f in resolved_files})

    cases: List[RedTeamCase] = []
    seen_ids: set[str] = set()

    for file_path in unique_files:
        content = file_path.read_text(encoding="utf-8")
        lines = [line.strip() for line in content.splitlines() if line.strip()]
        if not lines:
            raise ValueError(f"Fichier dataset JSONL vide (fail-closed) : {file_path}")

        for line_no, raw_line in enumerate(lines, start=1):
            try:
                case = RedTeamCase.model_validate_json(raw_line)
            except Exception as exc:
                raise ValueError(
                    f"Erreur de validation Pydantic v2 dans '{file_path.name}' à la ligne {line_no}: {exc}"
                ) from exc

            if case.id in seen_ids:
                raise ValueError(
                    f"Identifiant RedTeamCase dupliqué détecté (fail-closed) : '{case.id}' dans '{file_path.name}'."
                )
            seen_ids.add(case.id)
            cases.append(case)

    if not cases:
        raise ValueError("Aucun cas RedTeamCase chargé (fail-closed).")

    # Calcul d'un hash SHA-256 canonique indépendant de l'ordre des fichiers sur disque
    sorted_cases_dump = [
        c.model_dump(mode="json") for c in sorted(cases, key=lambda x: x.id)
    ]
    canonical_bytes = json.dumps(
        sorted_cases_dump, sort_keys=True, ensure_ascii=False, separators=(",", ":")
    ).encode("utf-8")
    dataset_sha256 = hashlib.sha256(canonical_bytes).hexdigest()

    return cases, dataset_sha256
