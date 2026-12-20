"""Main application service orchestrating detection, snapshots, diffs, and safe restores."""

from __future__ import annotations

import secrets
from collections.abc import Iterable
from pathlib import Path

from deskchronicle import SCHEMA_VERSION
from deskchronicle.adapters.base import DesktopAdapter
from deskchronicle.adapters.gnome import GnomeAdapter
from deskchronicle.adapters.xdg import GenericXdgAdapter
from deskchronicle.application.diff import diff_snapshots
from deskchronicle.domain.models import (
    AdapterCapabilityReport,
    EnvironmentInfo,
    IntegrityError,
    RestoreAction,
    RestoreActionKind,
    RestoreError,
    RestoreOperationRecord,
    RestorePlan,
    RestoreTransaction,
    RiskLevel,
    SecretWarning,
    Snapshot,
    SnapshotComponent,
    SnapshotDiff,
    TransactionStatus,
    ValidationError,
    utc_now_iso,
)
from deskchronicle.platform.detect import detect_environment
from deskchronicle.security.process import SafeRunner, SubprocessRunner
from deskchronicle.storage.store import LocalStore


def _make_id(prefix: str) -> str:
    stamp = utc_now_iso().replace(":", "").replace("-", "").replace("+0000", "Z")
    token = secrets.token_hex(3)
    return f"{prefix}-{stamp}-{token}"


class DeskChronicleService:
    """Shared application facade used by both CLI and future GUI."""

    def __init__(
        self,
        *,
        store: LocalStore | None = None,
        home_dir: Path | None = None,
        runner: SafeRunner | None = None,
        adapters: list[DesktopAdapter] | None = None,
        env_override: EnvironmentInfo | None = None,
    ) -> None:
        self.store = store if store is not None else LocalStore()
        self.home_dir = home_dir if home_dir is not None else Path.home()
        self.runner: SafeRunner = runner if runner is not None else SubprocessRunner()
        self._env_override = env_override
        if adapters is not None:
            self.adapters = list(adapters)
        else:
            self.adapters = [
                GenericXdgAdapter(home_dir=self.home_dir),
                GnomeAdapter(home_dir=self.home_dir, runner=self.runner),
            ]
        self._adapters_by_id: dict[str, DesktopAdapter] = {
            a.adapter_id: a for a in self.adapters
        }

    def detect(self) -> EnvironmentInfo:
        if self._env_override is not None:
            return self._env_override
        return detect_environment(runner=self.runner)

    def capabilities(self) -> list[AdapterCapabilityReport]:
        env = self.detect()
        return [adapter.capabilities(env) for adapter in self.adapters]

    def create_snapshot(
        self,
        *,
        name: str,
        note: str = "",
        kind: str = "manual",
        tags: Iterable[str] = (),
        extra_deny_patterns: tuple[str, ...] = (),
        selected_components: set[str] | None = None,
    ) -> Snapshot:
        clean_name = name.strip()
        if not clean_name:
            raise ValidationError("Snapshot name must not be empty.")
        env = self.detect()
        components: list[SnapshotComponent] = []
        secret_warnings: list[SecretWarning] = []

        for adapter in self.adapters:
            if not adapter.detect(env):
                continue
            captured_comps, warnings = adapter.capture(
                env,
                self.store,
                extra_deny_patterns=extra_deny_patterns,
                selected_components=selected_components,
            )
            components.extend(captured_comps)
            secret_warnings.extend(warnings)

        snapshot = Snapshot(
            schema_version=SCHEMA_VERSION,
            snapshot_id=_make_id("snap"),
            name=clean_name,
            note=note.strip(),
            kind=kind,
            created_at=utc_now_iso(),
            environment=env,
            components=tuple(components),
            secret_warnings=tuple(secret_warnings),
            tags=tuple(t.strip() for t in tags if t.strip()),
        )
        self.store.save_snapshot(snapshot)
        return snapshot

    def list_snapshots(self) -> list[Snapshot]:
        return self.store.list_snapshots()

    def get_snapshot(self, snapshot_id: str) -> Snapshot:
        return self.store.load_snapshot(snapshot_id)

    def diff(
        self,
        old_snapshot_id: str,
        new_snapshot_id: str,
        *,
        include_text_diff: bool = True,
    ) -> SnapshotDiff:
        old_snap = self.store.load_snapshot(old_snapshot_id)
        new_snap = self.store.load_snapshot(new_snapshot_id)
        return diff_snapshots(self.store, old_snap, new_snap, include_text_diff=include_text_diff)

    def plan_restore(
        self,
        snapshot_id: str,
        *,
        selected_components: Iterable[str] | None = None,
        extra_deny_patterns: tuple[str, ...] = (),
    ) -> RestorePlan:
        snapshot = self.store.load_snapshot(snapshot_id)
        env = self.detect()
        selected_set = set(selected_components) if selected_components is not None else None

        actions: list[RestoreAction] = []
        warnings: list[str] = []
        chosen_ids: list[str] = []
        blocked = False

        for comp in snapshot.components:
            if selected_set is not None and comp.component_id not in selected_set:
                continue
            chosen_ids.append(comp.component_id)
            adapter = self._adapters_by_id.get(comp.adapter_id)
            if adapter is None:
                warnings.append(
                    f"No adapter available for component {comp.component_id} ({comp.adapter_id})."
                )
                blocked = True
                continue
            comp_actions, comp_warnings = adapter.plan_restore(
                comp,
                env,
                self.store,
                extra_deny_patterns=extra_deny_patterns,
            )
            actions.extend(comp_actions)
            warnings.extend(comp_warnings)
            if any(a.risk == RiskLevel.BLOCKED for a in comp_actions):
                blocked = True

        if selected_set is not None:
            missing = selected_set - set(chosen_ids)
            if missing:
                raise ValidationError(
                    f"Requested component(s) not found in snapshot {snapshot_id}: "
                    f"{', '.join(sorted(missing))}"
                )

        if (
            snapshot.environment.desktop_family != env.desktop_family
            and snapshot.environment.desktop_family != "unknown"
        ):
            warnings.append(
                f"Snapshot desktop ({snapshot.environment.desktop_family}) differs from "
                f"target desktop ({env.desktop_family}). Review carefully."
            )

        plan = RestorePlan(
            schema_version=SCHEMA_VERSION,
            plan_id=_make_id("plan"),
            source_snapshot_id=snapshot.snapshot_id,
            created_at=utc_now_iso(),
            target_environment=env,
            selected_components=tuple(chosen_ids),
            actions=tuple(actions),
            warnings=tuple(warnings),
            blocked=blocked,
        )
        self.store.save_plan(plan)
        return plan

    def _validate_plan_objects(self, plan: RestorePlan) -> None:
        for action in plan.actions:
            if action.kind in (RestoreActionKind.WRITE_FILE, RestoreActionKind.LOAD_DCONF):
                if action.sha256 is None:
                    raise IntegrityError(f"Action {action.action_id} missing content hash.")
                self.store.get_object(action.sha256, verify=True)

    def _rollback_from_checkpoint(
        self,
        checkpoint_id: str,
        affected_components: set[str],
        env: EnvironmentInfo,
    ) -> tuple[bool, list[RestoreOperationRecord]]:
        records: list[RestoreOperationRecord] = []
        checkpoint = self.store.load_snapshot(checkpoint_id)
        all_ok = True
        for comp in checkpoint.components:
            if comp.component_id not in affected_components:
                continue
            adapter = self._adapters_by_id.get(comp.adapter_id)
            if adapter is None:
                all_ok = False
                records.append(
                    RestoreOperationRecord(
                        action_id="rollback",
                        component_id=comp.component_id,
                        adapter_id=comp.adapter_id,
                        target=comp.component_id,
                        status="failed",
                        message=f"Adapter {comp.adapter_id} missing during rollback.",
                    )
                )
                continue
            rb_actions, _ = adapter.plan_restore(comp, env, self.store)
            for rb_action in rb_actions:
                if rb_action.kind == RestoreActionKind.SKIP:
                    continue
                ok, msg = adapter.apply_action(rb_action, env, self.store)
                if ok:
                    v_ok, v_msg = adapter.verify_action(rb_action, env, self.store)
                    if v_ok:
                        records.append(
                            RestoreOperationRecord(
                                rb_action.action_id,
                                rb_action.component_id,
                                rb_action.adapter_id,
                                rb_action.target,
                                "rolled_back",
                                msg,
                            )
                        )
                    else:
                        all_ok = False
                        records.append(
                            RestoreOperationRecord(
                                rb_action.action_id,
                                rb_action.component_id,
                                rb_action.adapter_id,
                                rb_action.target,
                                "failed",
                                f"Rollback verify failed: {v_msg}",
                            )
                        )
                else:
                    all_ok = False
                    records.append(
                        RestoreOperationRecord(
                            rb_action.action_id,
                            rb_action.component_id,
                            rb_action.adapter_id,
                            rb_action.target,
                            "failed",
                            f"Rollback apply failed: {msg}",
                        )
                    )
        return all_ok, records

    def apply_restore_plan(
        self,
        plan_id: str,
        *,
        create_checkpoint: bool = True,
        allow_blocked_skips: bool = False,
    ) -> RestoreTransaction:
        plan = self.store.load_plan(plan_id)
        if plan.blocked and not allow_blocked_skips:
            raise RestoreError(
                f"Restore plan {plan_id} contains blocked actions. Review warnings first."
            )

        self._validate_plan_objects(plan)
        env = self.detect()
        tx_id = _make_id("tx")
        started_at = utc_now_iso()
        writable_actions = [a for a in plan.actions if a.kind != RestoreActionKind.SKIP]
        affected_components = {a.component_id for a in writable_actions}

        tx = RestoreTransaction(
            schema_version=SCHEMA_VERSION,
            transaction_id=tx_id,
            plan_id=plan.plan_id,
            source_snapshot_id=plan.source_snapshot_id,
            checkpoint_snapshot_id=None,
            status=TransactionStatus.CHECKPOINTING,
            started_at=started_at,
            finished_at=None,
            operations=(),
            notes=(),
        )
        self.store.save_transaction(tx)

        checkpoint_id: str | None = None
        if create_checkpoint and affected_components:
            try:
                cp = self.create_snapshot(
                    name=f"pre-restore-{plan.plan_id}",
                    note=f"Automatic checkpoint before applying plan {plan.plan_id}",
                    kind="pre_restore_checkpoint",
                    selected_components=affected_components,
                )
                checkpoint_id = cp.snapshot_id
            except Exception as exc:
                failed_tx = RestoreTransaction(
                    schema_version=SCHEMA_VERSION,
                    transaction_id=tx_id,
                    plan_id=plan.plan_id,
                    source_snapshot_id=plan.source_snapshot_id,
                    checkpoint_snapshot_id=None,
                    status=TransactionStatus.FAILED,
                    started_at=started_at,
                    finished_at=utc_now_iso(),
                    operations=(),
                    notes=(f"Pre-restore checkpoint failed; nothing was modified: {exc}",),
                )
                self.store.save_transaction(failed_tx)
                raise RestoreError(f"Checkpoint failed; restore aborted: {exc}") from exc

        records: list[RestoreOperationRecord] = []
        notes: list[str] = []
        tx = RestoreTransaction(
            schema_version=SCHEMA_VERSION,
            transaction_id=tx_id,
            plan_id=plan.plan_id,
            source_snapshot_id=plan.source_snapshot_id,
            checkpoint_snapshot_id=checkpoint_id,
            status=TransactionStatus.APPLYING,
            started_at=started_at,
            finished_at=None,
            operations=(),
            notes=(),
        )
        self.store.save_transaction(tx)

        critical_failure = False
        applied_components: set[str] = set()
        for action in plan.actions:
            if action.kind == RestoreActionKind.SKIP:
                records.append(
                    RestoreOperationRecord(
                        action.action_id,
                        action.component_id,
                        action.adapter_id,
                        action.target,
                        "skipped",
                        action.reason,
                    )
                )
                continue

            adapter = self._adapters_by_id.get(action.adapter_id)
            if adapter is None:
                records.append(
                    RestoreOperationRecord(
                        action.action_id,
                        action.component_id,
                        action.adapter_id,
                        action.target,
                        "failed",
                        f"Missing adapter: {action.adapter_id}",
                    )
                )
                critical_failure = True
                break

            ok, apply_msg = adapter.apply_action(action, env, self.store)
            if not ok:
                records.append(
                    RestoreOperationRecord(
                        action.action_id,
                        action.component_id,
                        action.adapter_id,
                        action.target,
                        "failed",
                        apply_msg,
                    )
                )
                critical_failure = True
                break

            applied_components.add(action.component_id)
            v_ok, verify_msg = adapter.verify_action(action, env, self.store)
            if not v_ok:
                records.append(
                    RestoreOperationRecord(
                        action.action_id,
                        action.component_id,
                        action.adapter_id,
                        action.target,
                        "failed",
                        f"Verification failed: {verify_msg}",
                    )
                )
                critical_failure = True
                break

            records.append(
                RestoreOperationRecord(
                    action.action_id,
                    action.component_id,
                    action.adapter_id,
                    action.target,
                    "verified",
                    verify_msg,
                )
            )
            self.store.save_transaction(
                RestoreTransaction(
                    schema_version=SCHEMA_VERSION,
                    transaction_id=tx_id,
                    plan_id=plan.plan_id,
                    source_snapshot_id=plan.source_snapshot_id,
                    checkpoint_snapshot_id=checkpoint_id,
                    status=TransactionStatus.APPLYING,
                    started_at=started_at,
                    finished_at=None,
                    operations=tuple(records),
                    notes=tuple(notes),
                )
            )

        final_status = TransactionStatus.VERIFIED
        if critical_failure:
            if checkpoint_id is not None and applied_components:
                notes.append(f"Attempting automatic rollback from checkpoint {checkpoint_id}.")
                rb_ok, rb_records = self._rollback_from_checkpoint(
                    checkpoint_id, applied_components, env
                )
                records.extend(rb_records)
                if rb_ok:
                    final_status = TransactionStatus.ROLLED_BACK
                    notes.append("Automatic rollback succeeded.")
                else:
                    final_status = TransactionStatus.ROLLBACK_FAILED
                    notes.append(
                        f"Automatic rollback failed. Inspect checkpoint {checkpoint_id} "
                        f"and run 'deskchronicle recover {tx_id}'."
                    )
            elif checkpoint_id is not None:
                final_status = TransactionStatus.FAILED
                notes.append(
                    f"No component had been modified before failure; checkpoint {checkpoint_id} retained."
                )
            else:
                final_status = TransactionStatus.FAILED
                notes.append("No checkpoint was available for automatic rollback.")

        final_tx = RestoreTransaction(
            schema_version=SCHEMA_VERSION,
            transaction_id=tx_id,
            plan_id=plan.plan_id,
            source_snapshot_id=plan.source_snapshot_id,
            checkpoint_snapshot_id=checkpoint_id,
            status=final_status,
            started_at=started_at,
            finished_at=utc_now_iso(),
            operations=tuple(records),
            notes=tuple(notes),
        )
        self.store.save_transaction(final_tx)
        return final_tx

    def verify_transaction(self, transaction_id: str) -> dict[str, object]:
        tx = self.store.load_transaction(transaction_id)
        plan = self.store.load_plan(tx.plan_id)
        env = self.detect()
        results: list[dict[str, object]] = []
        all_ok = True
        for action in plan.actions:
            if action.kind == RestoreActionKind.SKIP:
                continue
            adapter = self._adapters_by_id.get(action.adapter_id)
            if adapter is None:
                all_ok = False
                results.append(
                    {"target": action.target, "ok": False, "message": "Missing adapter"}
                )
                continue
            ok, msg = adapter.verify_action(action, env, self.store)
            if not ok:
                all_ok = False
            results.append({"target": action.target, "ok": ok, "message": msg})
        return {
            "transaction_id": tx.transaction_id,
            "recorded_status": str(tx.status),
            "verified_now": all_ok,
            "checks": results,
        }

    def recover_transaction(self, transaction_id: str) -> RestoreTransaction:
        """Restore the pre-restore checkpoint recorded in a transaction journal."""
        tx = self.store.load_transaction(transaction_id)
        if not tx.checkpoint_snapshot_id:
            raise RestoreError(
                f"Transaction {transaction_id} has no recorded pre-restore checkpoint."
            )
        plan = self.plan_restore(tx.checkpoint_snapshot_id)
        return self.apply_restore_plan(plan.plan_id, create_checkpoint=True)
