"""Human-readable and machine-readable snapshot diffing."""

from __future__ import annotations

import difflib

from deskchronicle.domain.models import (
    CapturedItem,
    ComponentDiff,
    ItemDiff,
    Snapshot,
    SnapshotDiff,
)
from deskchronicle.storage.store import LocalStore

MAX_TEXT_DIFF_BYTES = 256 * 1024


def _build_unified_diff(
    store: LocalStore,
    old_item: CapturedItem | None,
    new_item: CapturedItem | None,
    key: str,
) -> str | None:
    if old_item and not old_item.is_text:
        return None
    if new_item and not new_item.is_text:
        return None
    if (old_item and old_item.size_bytes > MAX_TEXT_DIFF_BYTES) or (
        new_item and new_item.size_bytes > MAX_TEXT_DIFF_BYTES
    ):
        return None

    old_lines: list[str] = []
    new_lines: list[str] = []
    if old_item:
        old_lines = (
            store.get_object(old_item.sha256, verify=True)
            .decode("utf-8", errors="replace")
            .splitlines(keepends=True)
        )
    if new_item:
        new_lines = (
            store.get_object(new_item.sha256, verify=True)
            .decode("utf-8", errors="replace")
            .splitlines(keepends=True)
        )
    diff_lines = list(
        difflib.unified_diff(
            old_lines,
            new_lines,
            fromfile=f"a/{key}",
            tofile=f"b/{key}",
            lineterm="\n",
        )
    )
    return "".join(diff_lines) if diff_lines else None


def diff_snapshots(
    store: LocalStore,
    old_snap: Snapshot,
    new_snap: Snapshot,
    *,
    include_text_diff: bool = True,
) -> SnapshotDiff:
    """Compare two snapshots component-by-component and item-by-item."""
    old_comps = {c.component_id: c for c in old_snap.components}
    new_comps = {c.component_id: c for c in new_snap.components}
    all_ids = sorted(old_comps.keys() | new_comps.keys())

    comp_diffs: list[ComponentDiff] = []
    for cid in all_ids:
        old_c = old_comps.get(cid)
        new_c = new_comps.get(cid)
        old_items = {i.key: i for i in old_c.items} if old_c else {}
        new_items = {i.key: i for i in new_c.items} if new_c else {}
        all_keys = sorted(old_items.keys() | new_items.keys())

        item_diffs: list[ItemDiff] = []
        unchanged = 0
        for key in all_keys:
            oi = old_items.get(key)
            ni = new_items.get(key)
            if oi is None and ni is not None:
                text = _build_unified_diff(store, None, ni, key) if include_text_diff else None
                item_diffs.append(
                    ItemDiff(key, "added", None, ni.sha256, None, ni.size_bytes, text)
                )
            elif ni is None and oi is not None:
                text = _build_unified_diff(store, oi, None, key) if include_text_diff else None
                item_diffs.append(
                    ItemDiff(key, "removed", oi.sha256, None, oi.size_bytes, None, text)
                )
            elif oi is not None and ni is not None:
                if oi.sha256 == ni.sha256:
                    unchanged += 1
                else:
                    text = _build_unified_diff(store, oi, ni, key) if include_text_diff else None
                    item_diffs.append(
                        ItemDiff(key, "modified", oi.sha256, ni.sha256, oi.size_bytes, ni.size_bytes, text)
                    )

        if old_c is None:
            status = "added"
        elif new_c is None:
            status = "removed"
        elif item_diffs:
            status = "modified"
        else:
            status = "unchanged"

        comp_diffs.append(
            ComponentDiff(
                component_id=cid,
                change=status,
                item_diffs=tuple(item_diffs),
                unchanged_count=unchanged,
            )
        )

    return SnapshotDiff(
        old_snapshot_id=old_snap.snapshot_id,
        new_snapshot_id=new_snap.snapshot_id,
        components=tuple(comp_diffs),
    )
