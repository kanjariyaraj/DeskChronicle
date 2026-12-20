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

    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("detect", help="Detect OS, desktop environment, session, and tools.")
    sub.add_parser("capabilities", help="Show honest per-adapter capability report.")

    # snapshot
    snap_parser = sub.add_parser("snapshot", help="Create, list, and inspect snapshots.")
    snap_sub = snap_parser.add_subparsers(dest="snapshot_cmd", required=True)

    snap_create = snap_sub.add_parser("create", help="Capture a new named snapshot.")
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

    snap_sub.add_parser("list", help="List saved snapshots.")

    snap_show = snap_sub.add_parser("show", help="Show details of a snapshot.")
    snap_show.add_argument("snapshot_id", help="Snapshot ID.")

    # diff
    diff_parser = sub.add_parser("diff", help="Compare two snapshots.")
    diff_parser.add_argument("old_snapshot_id", help="Baseline snapshot ID.")
    diff_parser.add_argument("new_snapshot_id", help="Target snapshot ID.")
    diff_parser.add_argument(
        "--no-text", action="store_true", help="Omit unified text diffs."
    )

    # restore
    restore_parser = sub.add_parser("restore", help="Plan, apply, and verify restores.")
    restore_sub = restore_parser.add_subparsers(dest="restore_cmd", required=True)

    restore_plan = restore_sub.add_parser(
        "plan", help="Create a dry-run restore plan (does not modify live state)."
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
        "apply", help="Apply a previously generated restore plan with checkpointing."
    )
    restore_apply.add_argument("plan_id", help="Restore plan ID.")
    restore_apply.add_argument(
        "--yes", action="store_true", help="Confirm write operation non-interactively."
    )

    restore_verify = restore_sub.add_parser(
        "verify", help="Re-verify current desktop state against a transaction."
    )
    restore_verify.add_argument("transaction_id", help="Transaction ID.")

    # recover
    recover_parser = sub.add_parser(
        "recover", help="Roll back desktop state using a transaction's recovery checkpoint."
    )
    recover_parser.add_argument("transaction_id", help="Transaction ID.")
    recover_parser.add_argument(
        "--yes", action="store_true", help="Confirm recovery non-interactively."
    )

    # storage
    storage_parser = sub.add_parser("storage", help="Inspect and verify local storage.")
    storage_sub = storage_parser.add_subparsers(dest="storage_cmd", required=True)
    storage_sub.add_parser("check", help="Verify manifest and SHA-256 object integrity.")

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
        parser.error(f"Unknown command: {args.command}")
    except DeskChronicleError as exc:
        if args.json_output:
            _print_json({"error": str(exc)})
        else:
            print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0
