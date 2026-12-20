"""Path validation, traversal prevention, and symlink-escape protection."""

from __future__ import annotations

import os
import stat
from pathlib import Path, PurePosixPath

from deskchronicle.domain.models import PolicyError, ValidationError


def validate_relative_path(rel_path: str) -> str:
    """Validate and normalize a POSIX-style relative path under an approved root."""
    if not rel_path or "\x00" in rel_path:
        raise ValidationError("Path must be non-empty and contain no null bytes.")
    if "\\" in rel_path:
        raise ValidationError(f"Backslashes are not permitted in path: {rel_path!r}")
    pure = PurePosixPath(rel_path)
    if pure.is_absolute():
        raise PolicyError(f"Absolute path rejected where relative path required: {rel_path!r}")
    if ".." in pure.parts:
        raise PolicyError(f"Path traversal segment rejected: {rel_path!r}")
    normalized = str(pure)
    if normalized in ("", "."):
        raise ValidationError(f"Path must point to a file inside root, not root itself: {rel_path!r}")
    return normalized


def sanitize_file_mode(mode: int) -> int:
    """Strip setuid, setgid, and sticky bits; keep only standard rwx bits."""
    return mode & 0o0777


def _is_within_root(candidate: Path, root_resolved: Path) -> bool:
    try:
        candidate.relative_to(root_resolved)
        return True
    except ValueError:
        return False


def ensure_regular_file_no_escape(root: Path, rel_path: str) -> Path:
    """Return resolved path for an existing regular file strictly confined to `root`.

    Rejects:
    - Traversal or absolute relative paths
    - Any symlink in the target or its parent chain pointing outside `root`
    - Non-regular files (directories, FIFOs, sockets, device nodes)
    """
    clean_rel = validate_relative_path(rel_path)
    root_resolved = root.resolve(strict=False)
    candidate = root_resolved / clean_rel

    # Check every parent component and the leaf itself against symlinks escaping root
    current = root_resolved
    for part in PurePosixPath(clean_rel).parts:
        current = current / part
        if current.is_symlink():
            target_resolved = current.resolve(strict=False)
            if not _is_within_root(target_resolved, root_resolved):
                raise PolicyError(f"Symlink escapes approved root: {clean_rel!r}")

    try:
        lstat_info = os.lstat(candidate)
    except OSError as exc:
        raise ValidationError(f"Cannot inspect path {clean_rel!r}: {exc}") from exc

    if stat.S_ISLNK(lstat_info.st_mode):
        raise PolicyError(f"Refusing to follow symlink leaf during capture: {clean_rel!r}")
    if not stat.S_ISREG(lstat_info.st_mode):
        raise PolicyError(f"Only regular files are supported: {clean_rel!r}")

    resolved = candidate.resolve(strict=True)
    if not _is_within_root(resolved, root_resolved):
        raise PolicyError(f"Resolved path escapes approved root: {clean_rel!r}")
    return resolved


def resolve_safe_target(root: Path, rel_path: str) -> Path:
    """Resolve a restore destination strictly inside `root`, rejecting escaping symlinks."""
    clean_rel = validate_relative_path(rel_path)
    root_resolved = root.resolve(strict=False)
    current = root_resolved
    parts = PurePosixPath(clean_rel).parts

    for idx, part in enumerate(parts):
        current = current / part
        is_leaf = idx == len(parts) - 1
        if current.is_symlink():
            if is_leaf:
                raise PolicyError(f"Refusing to overwrite symlink target: {clean_rel!r}")
            target_resolved = current.resolve(strict=False)
            if not _is_within_root(target_resolved, root_resolved):
                raise PolicyError(f"Parent symlink escapes approved root: {clean_rel!r}")

    resolved_target = current.resolve(strict=False)
    if not _is_within_root(resolved_target, root_resolved):
        raise PolicyError(f"Restore destination escapes approved root: {clean_rel!r}")
    return resolved_target
