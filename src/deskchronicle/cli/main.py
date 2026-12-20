"""Command-line interface calling the shared DeskChronicleService."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from deskchronicle import __version__
from deskchronicle.application.service import DeskChronicleService
from deskchronicle.domain.models import DeskChronicleError, TransactionStatus
from deskchronicle.storage.store import LocalStore


def _print_json(data: Any) -> None:
    print(json.dumps(data, indent=2, sort_keys=True))


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="deskchronicle",
        description="Local-first Linux desktop state, versioning, and recovery platform.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument(
        "--store",
        type=Path,
        default=None,
        help="Override snapshot store path (default: $XDG_DATA_HOME/deskchronicle).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        dest="json_output",
        help="Emit machine-readable JSON output.",
    )

    common = argparse.ArgumentParser(add_help=False)
    common.add_argument(
        "--store",
        type=Path,
        default=argparse.SUPPRESS,
        help="Override snapshot store path (default: $XDG_DATA_HOME/deskchronicle).",
    )
    common.add_argument(
        "--json",
        action="store_true",
        dest="json_output",
        default=argparse.SUPPRESS,
        help="Emit machine-readable JSON output.",
    )

    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser(
        "detect",
        parents=[common],
        help="Detect OS, desktop environment, session, and tools.",
    )
    sub.add_parser(
        "capabilities",
        parents=[common],
        help="Show honest per-adapter capability report.",
    )

    # snapshot
    snap_parser = sub.add_parser(
        "snapshot", parents=[common], help="Create, list, and inspect snapshots."
    )
    snap_sub = snap_parser.add_subparsers(dest="snapshot_cmd", required=True)

    snap_create = snap_sub.add_parser(
        "create", parents=[common], help="Capture a new named snapshot."
    )
    snap_create.add_argument("--name", required=True, help="Human-readable snapshot name.")
    snap_create.add_argument("--note", default="", help="Optional description note.")
    snap_create.add_argument(
        "--tag", action="append", dest="tags", default=[], help="Optional tag (repeatable)."
    )
    snap_create.add_argument(
        "--component",
        action="append",
        dest="components",
        default=None,
        help="Restrict capture to specific component ID(s).",
    )

    snap_sub.add_parser("list", parents=[common], help="List saved snapshots.")

    snap_show = snap_sub.add_parser(
        "show", parents=[common], help="Show details of a snapshot."
    )
    snap_show.add_argument("snapshot_id", help="Snapshot ID.")

    # diff
    diff_parser = sub.add_parser("diff", parents=[common], help="Compare two snapshots.")
    diff_parser.add_argument("old_snapshot_id", help="Baseline snapshot ID.")
    diff_parser.add_argument("new_snapshot_id", help="Target snapshot ID.")
    diff_parser.add_argument(
        "--no-text", action="store_true", help="Omit unified text diffs."
    )

    # restore
    restore_parser = sub.add_parser(
        "restore", parents=[common], help="Plan, apply, and verify restores."
    )
    restore_sub = restore_parser.add_subparsers(dest="restore_cmd", required=True)

    restore_plan = restore_sub.add_parser(
        "plan",
        parents=[common],
        help="Create a dry-run restore plan (does not modify live state).",
    )
    restore_plan.add_argument("snapshot_id", help="Source snapshot ID.")
    restore_plan.add_argument(
        "--component",
        action="append",
        dest="components",
        default=None,
        help="Select component ID(s) to restore.",
    )

    restore_apply = restore_sub.add_parser(
        "apply",
        parents=[common],
        help="Apply a previously generated restore plan with checkpointing.",
    )
    restore_apply.add_argument("plan_id", help="Restore plan ID.")
    restore_apply.add_argument(
        "--yes", action="store_true", help="Confirm write operation non-interactively."
    )

    restore_verify = restore_sub.add_parser(
        "verify",
        parents=[common],
        help="Re-verify current desktop state against a transaction.",
    )
    restore_verify.add_argument("transaction_id", help="Transaction ID.")

    # recover
    recover_parser = sub.add_parser(
        "recover",
        parents=[common],
        help="Roll back desktop state using a transaction's recovery checkpoint.",
    )
    recover_parser.add_argument("transaction_id", help="Transaction ID.")
    recover_parser.add_argument(
        "--yes", action="store_true", help="Confirm recovery non-interactively."
    )

    # storage
    storage_parser = sub.add_parser(
        "storage", parents=[common], help="Inspect, verify, and prune local storage."
    )
    storage_sub = storage_parser.add_subparsers(dest="storage_cmd", required=True)
    storage_sub.add_parser(
        "check", parents=[common], help="Verify manifest and SHA-256 object integrity."
    )
    storage_prune = storage_sub.add_parser(
        "prune", parents=[common], help="Preview or apply snapshot retention pruning."
    )
    storage_prune.add_argument("--keep-last", type=int, default=10, help="Recent snapshots to keep.")
    storage_prune.add_argument("--keep-tag", default="pinned", help="Protect snapshots with this tag.")
    storage_prune.add_argument(
        "--apply", action="store_true", help="Actually delete unkept snapshots and orphan objects."
    )
    storage_prune.add_argument(
        "--yes", action="store_true", help="Confirm deletion non-interactively when --apply is set."
    )

    # profile (Phase 3)
    profile_parser = sub.add_parser(
        "profile", parents=[common], help="Export, inspect, and import .dstate profiles."
    )
    profile_sub = profile_parser.add_subparsers(dest="profile_cmd", required=True)
    p_export = profile_sub.add_parser(
        "export", parents=[common], help="Export a snapshot to a .dstate archive."
    )
    p_export.add_argument("snapshot_id", help="Snapshot ID.")
    p_export.add_argument("--output", type=Path, required=True, help="Destination .dstate path.")
    p_export.add_argument("--license", dest="license_id", default="", help="Optional SPDX license ID.")
    p_export.add_argument("--note", default="", help="Optional provenance note.")
    p_inspect = profile_sub.add_parser(
        "inspect", parents=[common], help="Validate and inspect a .dstate archive."
    )
    p_inspect.add_argument("archive", type=Path, help="Path to .dstate file.")
    p_import = profile_sub.add_parser(
        "import", parents=[common], help="Validate and import a .dstate archive."
    )
    p_import.add_argument("archive", type=Path, help="Path to .dstate file.")

    # drift (Phase 4)
    drift_parser = sub.add_parser(
        "drift", parents=[common], help="Compare live desktop state against a snapshot."
    )
    drift_parser.add_argument("snapshot_id", help="Baseline snapshot ID.")
    drift_parser.add_argument("--no-text", action="store_true", help="Omit unified text diffs.")

    # history (Phase 4)
    history_parser = sub.add_parser(
        "history", parents=[common], help="Optional local Git history mirror."
    )
    history_sub = history_parser.add_subparsers(dest="history_cmd", required=True)
    h_sync = history_sub.add_parser(
        "sync-git",
        parents=[common],
        help="Mirror manifest and text configs into a local Git repo (no push).",
    )
    h_sync.add_argument("snapshot_id", help="Snapshot ID.")
    h_sync.add_argument("--repo", type=Path, required=True, help="Local Git directory path.")

    # migrate (Phase 7)
    migrate_parser = sub.add_parser(
        "migrate", parents=[common], help="Cross-desktop migration previews."
    )
    migrate_sub = migrate_parser.add_subparsers(dest="migrate_cmd", required=True)
    m_prev = migrate_sub.add_parser(
        "preview", parents=[common], help="Preview semantic mappings to another DE."
    )
    m_prev.add_argument("snapshot_id", help="Source snapshot ID.")
    m_prev.add_argument("--target", required=True, help="Target DE family (e.g. kde, gnome, xfce).")

    # system-snapshots (Phase 7)
    sub.add_parser(
        "system-snapshots",
        parents=[common],
        help="Read-only check for Snapper/Timeshift availability.",
    )

    return parser


def _confirm_action(prompt: str) -> bool:
    if not sys.stdin.isatty():
        return False
    reply = input(f"{prompt} [y/N]: ").strip().lower()
    return reply in ("y", "yes")


def _cmd_detect(svc: DeskChronicleService, as_json: bool) -> int:
    env = svc.detect()
    if as_json:
        _print_json(env.to_dict())
        return 0
    print(f"OS:       {env.os_name} ({env.os_id} {env.os_version}) [{env.architecture}]")
    print(f"Desktop:  {env.desktop_raw} (family: {env.desktop_family}, version: {env.desktop_version})")
    print(f"Session:  {env.session_type} | D-Bus session: {'yes' if env.dbus_session_available else 'no'}")
    tools = ", ".join(sorted(env.available_tools.keys())) or "none detected"
    print(f"Tools:    {tools}")
    return 0


def _cmd_capabilities(svc: DeskChronicleService, as_json: bool) -> int:
    reports = svc.capabilities()
    if as_json:
        _print_json([r.to_dict() for r in reports])
        return 0
    for r in reports:
        state = "detected" if r.detected else "not active"
        print(f"[{r.adapter_id}] {r.display_name} ({state})")
        print(
            f"  capture={r.capture} diff={r.diff} plan={r.restore_plan} "
            f"apply={r.restore_apply} verify={r.verify} rollback={r.rollback}"
        )
        if r.missing_binaries:
            print(f"  missing binaries: {', '.join(r.missing_binaries)}")
        for note in r.known_limitations:
            print(f"  note: {note}")
    return 0


def _cmd_snapshot(svc: DeskChronicleService, args: argparse.Namespace) -> int:
    if args.snapshot_cmd == "create":
        selected = set(args.components) if args.components else None
        snap = svc.create_snapshot(
            name=args.name,
            note=args.note,
            tags=args.tags,
            selected_components=selected,
        )
        if args.json_output:
            _print_json(snap.to_dict())
            return 0
        print(f"Created snapshot {snap.snapshot_id} ({snap.name})")
        print(f"  components: {len(snap.components)} | items: {snap.total_items()} | bytes: {snap.total_bytes()}")
        if snap.secret_warnings:
            print(f"  WARNING: {len(snap.secret_warnings)} potential secret pattern warning(s). Review before sharing.")
        return 0

    if args.snapshot_cmd == "list":
        snaps = svc.list_snapshots()
        if args.json_output:
            _print_json([s.to_dict() for s in snaps])
            return 0
        if not snaps:
            print("No snapshots found.")
            return 0
        for s in snaps:
            print(
                f"{s.snapshot_id}  {s.created_at}  [{s.kind}]  "
                f"{s.name} ({s.total_items()} items, {s.total_bytes()} B)"
            )
        return 0

    snap = svc.get_snapshot(args.snapshot_id)
    if args.json_output:
        _print_json(snap.to_dict())
        return 0
    print(f"Snapshot: {snap.snapshot_id} — {snap.name}")
    print(f"Created:  {snap.created_at} | Kind: {snap.kind}")
    if snap.note:
        print(f"Note:     {snap.note}")
    for comp in snap.components:
        print(f"  - {comp.component_id} ({len(comp.items)} captured, {len(comp.skipped)} skipped)")
        for item in comp.items:
            print(f"      + {item.key} ({item.size_bytes} B, {item.sha256[:12]})")
        for skip in comp.skipped:
            print(f"      ~ skipped: {skip}")
    return 0


def _cmd_diff(svc: DeskChronicleService, args: argparse.Namespace) -> int:
    result = svc.diff(
        args.old_snapshot_id,
        args.new_snapshot_id,
        include_text_diff=not args.no_text,
    )
    if args.json_output:
        _print_json(result.to_dict())
        return 0
    print(f"Diff: {result.old_snapshot_id} -> {result.new_snapshot_id}")
    for comp in result.components:
        print(f"  [{comp.change}] {comp.component_id} (unchanged: {comp.unchanged_count})")
        for d in comp.item_diffs:
            print(f"    {d.change.upper()}: {d.key}")
            if d.unified_diff:
                for line in d.unified_diff.splitlines():
                    print(f"      {line}")
    return 0


def _cmd_restore(svc: DeskChronicleService, args: argparse.Namespace) -> int:
    if args.restore_cmd == "plan":
        plan = svc.plan_restore(
            args.snapshot_id,
            selected_components=args.components,
        )
        if args.json_output:
            _print_json(plan.to_dict())
            return 0
        print(f"Restore Plan: {plan.plan_id} (source: {plan.source_snapshot_id})")
        print(f"Blocked: {'yes' if plan.blocked else 'no'}")
        for action in plan.actions:
            print(f"  [{action.kind} | risk={action.risk}] {action.target} — {action.reason}")
        for warning in plan.warnings:
            print(f"  WARNING: {warning}")
        print(f"Run 'deskchronicle restore apply {plan.plan_id}' to execute.")
        return 0

    if args.restore_cmd == "apply":
        if not args.yes and not _confirm_action(
            f"Apply restore plan {args.plan_id} (a pre-restore checkpoint will be created first)?"
        ):
            print("Restore cancelled. No changes were made.", file=sys.stderr)
            return 2
        tx = svc.apply_restore_plan(args.plan_id)
        if args.json_output:
            _print_json(tx.to_dict())
            return 0 if tx.status == TransactionStatus.VERIFIED else 1
        print(f"Transaction: {tx.transaction_id} | Status: {tx.status}")
        if tx.checkpoint_snapshot_id:
            print(f"Checkpoint:  {tx.checkpoint_snapshot_id}")
        for op in tx.operations:
            print(f"  [{op.status}] {op.target} — {op.message}")
        for note in tx.notes:
            print(f"  NOTE: {note}")
        return 0 if tx.status == TransactionStatus.VERIFIED else 1

    report = svc.verify_transaction(args.transaction_id)
    if args.json_output:
        _print_json(report)
        return 0 if report["verified_now"] else 1
    print(
        f"Transaction {report['transaction_id']}: "
        f"recorded={report['recorded_status']} verified_now={report['verified_now']}"
    )
    for check in report["checks"]:  # type: ignore[union-attr]
        status = "OK" if check["ok"] else "FAIL"
        print(f"  [{status}] {check['target']} — {check['message']}")
    return 0 if report["verified_now"] else 1


def _cmd_recover(svc: DeskChronicleService, args: argparse.Namespace) -> int:
    if not args.yes and not _confirm_action(
        f"Recover desktop state from checkpoint of transaction {args.transaction_id}?"
    ):
        print("Recovery cancelled. No changes were made.", file=sys.stderr)
        return 2
    tx = svc.recover_transaction(args.transaction_id)
    if args.json_output:
        _print_json(tx.to_dict())
        return 0 if tx.status == TransactionStatus.VERIFIED else 1
    print(f"Recovery transaction: {tx.transaction_id} | Status: {tx.status}")
    for op in tx.operations:
        print(f"  [{op.status}] {op.target} — {op.message}")
    return 0 if tx.status == TransactionStatus.VERIFIED else 1


def _cmd_storage(svc: DeskChronicleService, args: argparse.Namespace) -> int:
    if args.storage_cmd == "prune":
        if args.apply and not args.yes and not _confirm_action(
            f"Prune unkept snapshots (keep last {args.keep_last}, tag={args.keep_tag!r})?"
        ):
            print("Prune cancelled. Nothing was deleted.", file=sys.stderr)
            return 2
        result = svc.prune_storage(
            keep_last=args.keep_last,
            keep_tag=args.keep_tag,
            apply_changes=args.apply,
        )
        if args.json_output:
            _print_json(result)
            return 0
        mode = "DRY-RUN" if result["dry_run"] else "APPLIED"
        print(f"Retention Prune ({mode}): keep={len(result['snapshots_kept'])} delete={len(result['snapshots_to_delete'])}")
        print(
            f"  orphan_objects={result['orphan_objects_count']} "
            f"estimated_reclaim={result['estimated_reclaim_bytes']} B"
        )
        return 0

    result = svc.store.verify_integrity()
    if args.json_output:
        _print_json(result)
        return 0 if result["ok"] else 1
    status = "OK" if result["ok"] else "FAILED"
    print(f"Storage Integrity: {status} ({result['store_root']})")
    print(
        f"  snapshots={result['snapshots_checked']} "
        f"unique_objects={result['unique_objects_checked']} "
        f"bytes={result['store_size_bytes']}"
    )
    for err in result["errors"]:
        print(f"  ERROR: {err}")
    return 0 if result["ok"] else 1


def _cmd_profile(svc: DeskChronicleService, args: argparse.Namespace) -> int:
    if args.profile_cmd == "export":
        res = svc.export_profile(
            args.snapshot_id,
            args.output,
            license_id=args.license_id,
            provenance_note=args.note,
        )
        if args.json_output:
            _print_json(res)
            return 0
        print(f"Exported profile: {res['output_path']} ({res['archive_bytes']} B)")
        print(f"  sha256: {res['archive_sha256']} | objects: {res['objects_exported']}")
        if res["secret_warnings_count"]:
            print(f"  WARNING: {res['secret_warnings_count']} potential secret warning(s). Review before sharing.")
        return 0

    if args.profile_cmd == "inspect":
        res = svc.inspect_profile(args.archive)
        if args.json_output:
            _print_json(res)
            return 0
        print(f"Profile valid: {res['snapshot_name']} ({res['snapshot_id']})")
        print(f"  format_version={res['format_version']} objects_verified={res['objects_verified']}")
        print(f"  components: {', '.join(res['components'])}")
        for hint in res["target_compatibility"]["hints"]:
            print(f"  HINT: {hint}")
        return 0

    res = svc.import_profile(args.archive)
    if args.json_output:
        _print_json(res)
        return 0
    print(f"Imported profile snapshot: {res['snapshot_id']} ({res['snapshot_name']})")
    print(f"  objects={res['objects_imported']} | {res['note']}")
    return 0


def _cmd_drift(svc: DeskChronicleService, args: argparse.Namespace) -> int:
    result = svc.detect_drift(args.snapshot_id, include_text_diff=not args.no_text)
    if args.json_output:
        _print_json(result.to_dict())
        return 0
    print(f"Drift: {result.old_snapshot_id} -> live")
    for comp in result.components:
        print(f"  [{comp.change}] {comp.component_id} (unchanged: {comp.unchanged_count})")
        for d in comp.item_diffs:
            print(f"    {d.change.upper()}: {d.key}")
            if d.unified_diff:
                for line in d.unified_diff.splitlines():
                    print(f"      {line}")
    return 0


def _cmd_history(svc: DeskChronicleService, args: argparse.Namespace) -> int:
    res = svc.mirror_to_git(args.snapshot_id, args.repo)
    if args.json_output:
        _print_json(res)
        return 0
    print(f"Mirrored {res['snapshot_id']} -> {res['repo_dir']} (commit {res['commit']}, local only)")
    print(f"  mirrored_items={res['mirrored_items']} skipped={len(res['skipped_items'])}")
    return 0


def _cmd_migrate(svc: DeskChronicleService, args: argparse.Namespace) -> int:
    res = svc.migration_preview(args.snapshot_id, args.target)
    if args.json_output:
        _print_json(res)
        return 0
    print(f"Migration Preview: {res['source_desktop']} -> {res['target_desktop']} (read-only)")
    for m in res["mappings"]:
        print(f"  [{m['confidence']}] {m['source_key']} -> {m['target_key']} = {m['suggested_value']}")
    for s in res["skipped"]:
        print(f"  [skipped] {s['component_id']} — {s['reason']}")
    print(f"Note: {res['note']}")
    return 0


def _cmd_system_snapshots(svc: DeskChronicleService, as_json: bool) -> int:
    res = svc.system_snapshots()
    if as_json:
        _print_json(res)
        return 0
    for name in ("snapper", "timeshift"):
        info = res[name]
        state = f"installed ({info['path']})" if info["installed"] else "not installed"
        print(f"{name}: {state}")
        print(f"  note: {info['note']}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    store = LocalStore(args.store) if args.store is not None else LocalStore()
    svc = DeskChronicleService(store=store)

    try:
        if args.command == "detect":
            return _cmd_detect(svc, args.json_output)
        if args.command == "capabilities":
            return _cmd_capabilities(svc, args.json_output)
        if args.command == "snapshot":
            return _cmd_snapshot(svc, args)
        if args.command == "diff":
            return _cmd_diff(svc, args)
        if args.command == "restore":
            return _cmd_restore(svc, args)
        if args.command == "recover":
            return _cmd_recover(svc, args)
        if args.command == "storage":
            return _cmd_storage(svc, args)
        if args.command == "profile":
            return _cmd_profile(svc, args)
        if args.command == "drift":
            return _cmd_drift(svc, args)
        if args.command == "history":
            return _cmd_history(svc, args)
        if args.command == "migrate":
            return _cmd_migrate(svc, args)
        if args.command == "system-snapshots":
            return _cmd_system_snapshots(svc, args.json_output)
        parser.error(f"Unknown command: {args.command}")
    except DeskChronicleError as exc:
        if args.json_output:
            _print_json({"error": str(exc)})
        else:
            print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0
