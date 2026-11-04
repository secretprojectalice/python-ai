"""Learner workspaces: persistent per-user, per-exercise directories on the host."""

import shutil
from pathlib import Path, PurePosixPath

from app.config import get_settings
from app.content import ExerciseDef

MAX_FILE_BYTES = 200_000
MAX_FILES = 50
SKIP_PARTS = {"__pycache__", ".pytest_cache"}


class WorkspaceError(ValueError):
    pass


def workspace_dir(user_id: int, exercise: ExerciseDef) -> Path:
    """Create the workspace from starter files on first access."""
    path = get_settings().data_dir / "workspaces" / str(user_id) / exercise.id
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(exercise.starter_dir, path)
    return path


def _safe_path(root: Path, relative: str) -> Path:
    rel = PurePosixPath(relative)
    if rel.is_absolute() or not rel.parts or ".." in rel.parts or rel.parts[0].startswith("."):
        raise WorkspaceError(f"Invalid path: {relative}")
    target = (root / rel).resolve()
    if not target.is_relative_to(root.resolve()):
        raise WorkspaceError(f"Invalid path: {relative}")
    return target


def read_files(root: Path) -> dict[str, str]:
    files: dict[str, str] = {}
    for path in sorted(root.rglob("*")):
        rel = path.relative_to(root)
        if not path.is_file() or SKIP_PARTS & set(rel.parts) or rel.parts[0].startswith("."):
            continue
        try:
            files[rel.as_posix()] = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue  # binary files are not shown in the editor
    return files


def write_files(root: Path, files: dict[str, str]) -> None:
    """Create or overwrite the given files. Files not listed are left untouched."""
    targets = {_safe_path(root, rel): content for rel, content in files.items()}
    if len(read_files(root).keys() | files.keys()) > MAX_FILES:
        raise WorkspaceError(f"Too many files (max {MAX_FILES}).")
    for content in targets.values():
        if len(content.encode()) > MAX_FILE_BYTES:
            raise WorkspaceError(f"File too large (max {MAX_FILE_BYTES} bytes).")
    for target, content in targets.items():
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
