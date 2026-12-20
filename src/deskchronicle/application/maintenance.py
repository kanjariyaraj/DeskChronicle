"""Retention policy pruning (dry-run by default) and read-only live drift detection."""

from __future__ import annotations

import shutil
from typing import Any

from deskchronicle.domain.models import Snapshot, ValidationError
from deskchronicle.storage.store import LocalStore


def plan_retention_prune(
    store: LocalStore,
    *,
    keep_last: int = 10,
    keep_tag: str = "pinned",
    apply_changes: bool = False,
) -> dict[str, Any]:
    """Compute (and optionally execute) retention pruning while protecting pinned snapshots."""
    if keep_last < 1:
        raise ValidationError("keep_last must be at least 1.")

    snapshots = store.list_snapshots()  # newest first
    keep_ids: set[str] = set()
    delete_snaps: list[Snapshot] = []

    manual_kept = 0
    for snap in snapshots:
        if keep_tag in snap.tags or snap.kind == "pre_restore_checkpoint" and manual_kept < keep_last:
            keep_ids.add(snap.snapshot_id)
            continue
        if manual_kept < keep_last:
            keep_ids.add(snap.snapshot_id)
            manual_kept += 1
        else:
            delete_snaps.append(snap)

    referenced_by_kept: set[str] = set()
    for snap in snapshots:
        if snap.snapshot_id in keep_ids:
            for comp in snap.components:
                for item in comp.items:
                    referenced_by_kept.add(item.sha256)

    orphan_objects: list[str] = []
    reclaim_bytes = 0
    if store.objects_dir.is_dir():
        for obj_file in store.objects_dir.rglob("*"):
            if obj_file.is_file() and obj_file.name not in referenced_by_kept:
                orphan_objects.append(obj_file.name)
                reclaim_bytes += obj_file.stat().st_size

    deleted_snapshots: list[str] = []
    deleted_objects = 0
    if apply_changes:
        for snap in delete_snaps:
            snap_dir = store.snapshots_dir / snap.snapshot_id
            if snap_dir.is_dir():
                shutil.rmtree(snap_dir)
                deleted_snapshots.append(snap.snapshot_id)
        for digest in orphan_objects:
            obj_path = store.objects_dir / digest[:2] / digest
            if obj_path.is_file():
                obj_path.unlink()
                deleted_objects += 1

    return {
        "dry_run": not apply_changes,
        "keep_last": keep_last,
        "keep_tag": keep_tag,
        "snapshots_kept": sorted(keep_ids),
        "snapshots_to_delete": [s.snapshot_id for s in delete_snaps],
        "snapshots_deleted": deleted_snapshots,
        "orphan_objects_count": len(orphan_objects),
        "objects_deleted": deleted_objects,
        "estimated_reclaim_bytes": reclaim_bytes,
    }
