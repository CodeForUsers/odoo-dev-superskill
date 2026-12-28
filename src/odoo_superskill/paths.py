"""Resolve the directory that holds skill scripts, templates, and references."""

from __future__ import annotations

import os
from pathlib import Path

_ENV_HOME = "ODOO_SUPERSKILL_HOME"


def _resolved(path: Path) -> Path | None:
    try:
        return path.expanduser().resolve()
    except OSError:
        return None


def _is_data_root(path: Path) -> bool:
    resolved = _resolved(path)
    if resolved is None:
        return False
    return (
        resolved.is_dir()
        and (resolved / "scripts" / "scaffold_module.py").is_file()
        and (resolved / "templates").is_dir()
        and (resolved / "references").is_dir()
        and (resolved / "SKILL.md").is_file()
    )


def _packaged_data() -> Path:
    return Path(__file__).resolve().parent / "data"


def _repository_root() -> Path | None:
    here = Path(__file__).resolve()
    for candidate in here.parents:
        if _is_data_root(candidate):
            return candidate
    return None


def data_root() -> Path:
    """Return the skill data directory.

    Resolution order:
    1. ``ODOO_SUPERSKILL_HOME`` when set and valid
    2. packaged data shipped inside the installed distribution
    3. the repository root for a clone or editable install
    """
    env_home = os.environ.get(_ENV_HOME)
    if env_home:
        candidate = Path(env_home)
        if _is_data_root(candidate):
            resolved = _resolved(candidate)
            if resolved is not None:
                return resolved

    packaged = _packaged_data()
    if _is_data_root(packaged):
        resolved = _resolved(packaged)
        if resolved is not None:
            return resolved

    repo = _repository_root()
    if repo is not None:
        return repo

    raise FileNotFoundError(
        "Could not locate odoo-superskill data. Set ODOO_SUPERSKILL_HOME to a "
        "directory containing SKILL.md, scripts/, templates/, and references/."
    )
