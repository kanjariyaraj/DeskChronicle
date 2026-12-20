"""Optional local Git history mirror for text configs and snapshot manifests only."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

from deskchronicle.domain.models import PolicyError, StorageError
from deskchronicle.security.paths import validate_relative_path
from deskchronicle.security.process import SafeRunner, SubprocessRunner
from deskchronicle.storage.store import LocalStore, atomic_write_bytes

MAX_GIT_TEXT_FILE_BYTES = 1 * 1024 * 1024  # 1 MiB cap per text file mirrored to Git


def mirror_snapshot_to_git(
    store: LocalStore,
    snapshot_id: str,
    repo_dir: Path,
    *,
    runner: SafeRunner | None = None,
) -> dict[str, Any]:
    """Mirror a snapshot's manifest and text-only payloads into a local Git repository.

    - Never touches remotes or pushes anywhere.
    - Never stores large binary assets in Git.
    - Uses shell-free `SafeRunner` calls.
    """
    git_bin = shutil.which("git")
    if not git_bin:
        raise StorageError("'git' utility is not installed.")
    active_runner = runner or SubprocessRunner()

    snapshot = store.load_snapshot(snapshot_id)
    repo = repo_dir.resolve(strict=False)
    repo.mkdir(parents=True, exist_ok=True)

    if not (repo / ".git").exists():
        res = active_runner.run([git_bin, "-C", str(repo), "init"], timeout_seconds=10.0)
        if res.returncode != 0:
            raise StorageError(f"git init failed: {res.stderr.strip()}")
        # Local repo-only identity fallback so commits work even on minimal systems
        active_runner.run(
            [git_bin, "-C", str(repo), "config", "user.name", "DeskChronicle"],
            timeout_seconds=5.0,
        )
        active_runner.run(
            [git_bin, "-C", str(repo), "config", "user.email", "local@deskchronicle.invalid"],
            timeout_seconds=5.0,
        )

    # Clear previously mirrored component tree safely (never touch .git)
    components_root = repo / "components"
    if components_root.is_dir() and not components_root.is_symlink():
        shutil.rmtree(components_root)
    manifest_target = repo / "manifest.json"
    manifest_bytes = (json.dumps(snapshot.to_dict(), indent=2, sort_keys=True) + "\n").encode("utf-8")
    atomic_write_bytes(manifest_target, manifest_bytes, mode=0o600)

    mirrored_items: list[str] = []
    skipped_items: list[str] = []

    for comp in snapshot.components:
        comp_dir = repo / "components" / validate_relative_path(comp.component_id.replace(":", "/"))
        for item in comp.items:
            if not item.is_text:
                skipped_items.append(f"{item.key}: binary asset skipped from Git history")
                continue
            if item.size_bytes > MAX_GIT_TEXT_FILE_BYTES:
                skipped_items.append(
                    f"{item.key}: exceeds {MAX_GIT_TEXT_FILE_BYTES} B Git text limit"
                )
                continue
            payload = store.get_object(item.sha256, verify=True)
            safe_name = item.key.replace(":", "_").lstrip("/")
            if safe_name.endswith("/"):
                safe_name = safe_name + "dump.ini"
            try:
                rel_leaf = validate_relative_path(safe_name)
            except PolicyError as exc:
                skipped_items.append(f"{item.key}: {exc}")
                continue
            target = comp_dir / rel_leaf
            atomic_write_bytes(target, payload, mode=0o600)
            mirrored_items.append(f"{comp.component_id}:{item.key}")

    add_res = active_runner.run([git_bin, "-C", str(repo), "add", "-A"], timeout_seconds=10.0)
    if add_res.returncode != 0:
        raise StorageError(f"git add failed: {add_res.stderr.strip()}")

    commit_msg = f"snapshot({snapshot.snapshot_id}): {snapshot.name}"
    commit_res = active_runner.run(
        [git_bin, "-C", str(repo), "commit", "--allow-empty", "-m", commit_msg],
        timeout_seconds=10.0,
    )
    if commit_res.returncode != 0:
        raise StorageError(f"git commit failed: {commit_res.stderr.strip()}")

    rev_res = active_runner.run(
        [git_bin, "-C", str(repo), "rev-parse", "--short", "HEAD"],
        timeout_seconds=5.0,
    )
    commit_hash = rev_res.stdout.strip() if rev_res.returncode == 0 else "unknown"

    return {
        "repo_dir": str(repo),
        "snapshot_id": snapshot.snapshot_id,
        "commit": commit_hash,
        "mirrored_items": len(mirrored_items),
        "skipped_items": skipped_items,
        "remote_pushed": False,
    }
