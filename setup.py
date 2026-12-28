"""Copy skill data into the package when building wheels and sdists."""

from __future__ import annotations

import shutil
from pathlib import Path

from setuptools import setup
from setuptools.command.build_py import build_py

ROOT = Path(__file__).resolve().parent
DATA_NAMES = (
    "SKILL.md",
    "README.md",
    "LICENSE",
    "skill-manifest.json",
    "pyproject.toml",
    "src",
    "bin",
    "references",
    "scripts",
    "templates",
)
IGNORE = shutil.ignore_patterns(
    "__pycache__",
    "*.pyc",
    "*.pyo",
    ".DS_Store",
    "*.egg-info",
)
SRC_IGNORE = shutil.ignore_patterns(
    "__pycache__",
    "*.pyc",
    "*.pyo",
    ".DS_Store",
    "*.egg-info",
    "data",
)


def copy_skill_data(dest_root: Path) -> None:
    dest_root.mkdir(parents=True, exist_ok=True)
    for name in DATA_NAMES:
        source = ROOT / name
        destination = dest_root / name
        if source.is_dir():
            if destination.exists():
                shutil.rmtree(destination)
            ignore = SRC_IGNORE if name == "src" else IGNORE
            shutil.copytree(source, destination, ignore=ignore)
        elif source.is_file():
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, destination)
        else:
            raise FileNotFoundError(f"Missing skill data: {source}")


class BuildPy(build_py):
    def run(self) -> None:
        super().run()
        copy_skill_data(Path(self.build_lib) / "odoo_superskill" / "data")


setup(cmdclass={"build_py": BuildPy})
