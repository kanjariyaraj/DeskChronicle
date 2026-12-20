"""GNOME adapter using supported `dconf` CLI interfaces via SafeRunner."""

from __future__ import annotations

import hashlib
from pathlib import Path

from deskchronicle.adapters.base import DesktopAdapter
from deskchronicle.domain.models import (
    AdapterCapabilityReport,
    CapabilityStatus,
    CapturedItem,
    EnvironmentInfo,
    RestoreAction,
    RestoreActionKind,
    RiskLevel,
    SecretWarning,
    SnapshotComponent,
)
from deskchronicle.security.policy import scan_bytes_for_secrets
from deskchronicle.security.process import SafeRunner, SubprocessRunner
from deskchronicle.storage.store import LocalStore

# Scoped GNOME desktop preference subpaths (avoids unrelated third-party app secrets).
DEFAULT_DCONF_SUBPATHS: tuple[tuple[str, str, str], ...] = (
    (
        "gnome:interface",
        "GNOME interface theme, icons, fonts, and appearance settings",
        "/org/gnome/desktop/interface/",
    ),
    (
        "gnome:wm",
        "GNOME window manager preferences and keybindings",
        "/org/gnome/desktop/wm/",
    ),
    (
        "gnome:shell",
        "GNOME Shell favorites and extension enablement state (not extension code)",
        "/org/gnome/shell/",
    ),
)


def _action_id(component_id: str, target: str) -> str:
    return hashlib.sha256(f"{component_id}:{target}".encode()).hexdigest()[:12]


class GnomeAdapter(DesktopAdapter):
    """Captures and restores scoped GNOME `dconf` settings via safe subprocess calls."""

    adapter_id = "gnome"
    display_name = "GNOME Desktop (dconf)"
    required_binaries = ("dconf",)
    requires_dbus_session = True
    requires_restart_or_logout = (
        "Most dconf changes apply immediately; some Shell extension states need re-login."
    )
    known_limitations = (
        "dconf dump exports only non-default values.",
        "dconf load is additive: newer keys absent from the snapshot are not deleted.",
        "dconf load bypasses GSettings schema validation; verify target GNOME version.",
        "dconf writes require an active D-Bus session bus (DBUS_SESSION_BUS_ADDRESS).",
        "GNOME extension code is not captured; only enabled/configuration keys under /org/gnome/shell/.",
    )

    def __init__(
        self,
        *,
        home_dir: Path | None = None,
        runner: SafeRunner | None = None,
        subpaths: tuple[tuple[str, str, str], ...] = DEFAULT_DCONF_SUBPATHS,
    ) -> None:
        super().__init__(home_dir=home_dir, runner=runner or SubprocessRunner())
        self._subpaths = subpaths

    def detect(self, env: EnvironmentInfo) -> bool:
        return env.desktop_family == "gnome"

    def capabilities(self, env: EnvironmentInfo) -> AdapterCapabilityReport:
        detected = self.detect(env)
        missing = tuple(b for b in self.required_binaries if b not in env.available_tools)
        if not detected:
            status = CapabilityStatus.UNSUPPORTED
            apply_status = CapabilityStatus.UNSUPPORTED
        elif missing:
            status = CapabilityStatus.READ_ONLY
            apply_status = CapabilityStatus.UNSUPPORTED
        elif not env.dbus_session_available:
            status = CapabilityStatus.PARTIAL
            apply_status = CapabilityStatus.UNSUPPORTED
        else:
            status = CapabilityStatus.EXPERIMENTAL
            apply_status = CapabilityStatus.EXPERIMENTAL

        return AdapterCapabilityReport(
            adapter_id=self.adapter_id,
            display_name=self.display_name,
            detected=detected,
            detection=CapabilityStatus.EXPERIMENTAL if detected else CapabilityStatus.UNSUPPORTED,
            inventory=status,
            capture=status if not missing else CapabilityStatus.UNSUPPORTED,
            diff=CapabilityStatus.EXPERIMENTAL if not missing else CapabilityStatus.UNSUPPORTED,
            restore_plan=status if not missing else CapabilityStatus.UNSUPPORTED,
            restore_apply=apply_status,
            verify=apply_status,
            rollback=apply_status,
            requires_dbus_session=self.requires_dbus_session,
            requires_restart_or_logout=self.requires_restart_or_logout,
            required_binaries=self.required_binaries,
            missing_binaries=missing,
            known_limitations=self.known_limitations,
        )

    def capture(
        self,
        env: EnvironmentInfo,
        store: LocalStore,
        extra_deny_patterns: tuple[str, ...] = (),
        selected_components: set[str] | None = None,
    ) -> tuple[list[SnapshotComponent], list[SecretWarning]]:
        if not self.detect(env):
            return [], []

        components: list[SnapshotComponent] = []
        secret_warnings: list[SecretWarning] = []
        dconf_bin = env.available_tools.get("dconf")

        assert self.runner is not None
        for comp_id, description, subpath in self._subpaths:
            if selected_components is not None and comp_id not in selected_components:
                continue

            if not dconf_bin:
                components.append(
                    SnapshotComponent(
                        component_id=comp_id,
                        adapter_id=self.adapter_id,
                        category="dconf",
                        description=description,
                        skipped=(f"dconf:{subpath}: 'dconf' binary not available",),
                    )
                )
                continue

            res = self.runner.run([dconf_bin, "dump", subpath], timeout_seconds=10.0)
            if res.returncode != 0:
                components.append(
                    SnapshotComponent(
                        component_id=comp_id,
                        adapter_id=self.adapter_id,
                        category="dconf",
                        description=description,
                        skipped=(
                            f"dconf:{subpath}: dump failed (exit {res.returncode}): "
                            f"{res.stderr.strip()}",
                        ),
                    )
                )
                continue

            data = res.stdout.encode("utf-8")
            key = f"dconf:{subpath}"
            findings = scan_bytes_for_secrets(key, data)
            warnings: list[str] = [
                "dconf dump contains only non-default values."
            ]
            if findings:
                secret_warnings.extend(findings)
                warnings.append(
                    f"{key}: potential secret pattern detected (review before sharing)"
                )

            digest, size_bytes = store.put_object(data)
            components.append(
                SnapshotComponent(
                    component_id=comp_id,
                    adapter_id=self.adapter_id,
                    category="dconf",
                    description=description,
                    items=(
                        CapturedItem(
                            key=key,
                            kind="dconf_dump",
                            sha256=digest,
                            size_bytes=size_bytes,
                            mode=0o600,
                            is_text=True,
                            portable=True,
                        ),
                    ),
                    warnings=tuple(warnings),
                )
            )

        return components, secret_warnings

    def plan_restore(
        self,
        component: SnapshotComponent,
        env: EnvironmentInfo,
        store: LocalStore,
        extra_deny_patterns: tuple[str, ...] = (),
    ) -> tuple[list[RestoreAction], list[str]]:
        actions: list[RestoreAction] = []
        warnings: list[str] = []

        if env.desktop_family != "gnome":
            warnings.append(
                f"Target desktop is {env.desktop_family!r}, not GNOME; skipping dconf restore."
            )
            for item in component.items:
                actions.append(
                    RestoreAction(
                        action_id=_action_id(component.component_id, item.key),
                        component_id=component.component_id,
                        adapter_id=self.adapter_id,
                        kind=RestoreActionKind.SKIP,
                        target=item.key,
                        sha256=item.sha256,
                        mode=0o600,
                        risk=RiskLevel.BLOCKED,
                        reason="Cross-DE dconf restore is blocked without explicit migration.",
                        size_bytes=item.size_bytes,
                    )
                )
            return actions, warnings

        dconf_bin = env.available_tools.get("dconf")
        for item in component.items:
            aid = _action_id(component.component_id, item.key)
            if not item.key.startswith("dconf:/") or not item.key.endswith("/"):
                actions.append(
                    RestoreAction(
                        action_id=aid,
                        component_id=component.component_id,
                        adapter_id=self.adapter_id,
                        kind=RestoreActionKind.SKIP,
                        target=item.key,
                        sha256=item.sha256,
                        mode=0o600,
                        risk=RiskLevel.BLOCKED,
                        reason="Invalid dconf subpath format.",
                        size_bytes=item.size_bytes,
                    )
                )
                continue

            if not dconf_bin:
                actions.append(
                    RestoreAction(
                        action_id=aid,
                        component_id=component.component_id,
                        adapter_id=self.adapter_id,
                        kind=RestoreActionKind.SKIP,
                        target=item.key,
                        sha256=item.sha256,
                        mode=0o600,
                        risk=RiskLevel.BLOCKED,
                        reason="'dconf' utility is not installed.",
                        size_bytes=item.size_bytes,
                    )
                )
                continue

            if not env.dbus_session_available:
                actions.append(
                    RestoreAction(
                        action_id=aid,
                        component_id=component.component_id,
                        adapter_id=self.adapter_id,
                        kind=RestoreActionKind.SKIP,
                        target=item.key,
                        sha256=item.sha256,
                        mode=0o600,
                        risk=RiskLevel.BLOCKED,
                        reason="No active D-Bus session bus (DBUS_SESSION_BUS_ADDRESS unset).",
                        size_bytes=item.size_bytes,
                    )
                )
                warnings.append(
                    f"Cannot restore {item.key} without an active D-Bus session bus."
                )
                continue

            if not store.has_object(item.sha256):
                actions.append(
                    RestoreAction(
                        action_id=aid,
                        component_id=component.component_id,
                        adapter_id=self.adapter_id,
                        kind=RestoreActionKind.SKIP,
                        target=item.key,
                        sha256=item.sha256,
                        mode=0o600,
                        risk=RiskLevel.BLOCKED,
                        reason="Missing dconf payload object in local store.",
                        size_bytes=item.size_bytes,
                    )
                )
                continue

            warnings.append(
                f"{item.key}: dconf load is additive and does not remove extra keys."
            )
            actions.append(
                RestoreAction(
                    action_id=aid,
                    component_id=component.component_id,
                    adapter_id=self.adapter_id,
                    kind=RestoreActionKind.LOAD_DCONF,
                    target=item.key,
                    sha256=item.sha256,
                    mode=0o600,
                    risk=RiskLevel.MEDIUM,
                    reason=(
                        "Load dconf dump via supported 'dconf load' "
                        "(additive; pre-restore checkpoint created first)."
                    ),
                    size_bytes=item.size_bytes,
                )
            )

        return actions, warnings

    def apply_action(
        self,
        action: RestoreAction,
        env: EnvironmentInfo,
        store: LocalStore,
    ) -> tuple[bool, str]:
        if action.kind != RestoreActionKind.LOAD_DCONF or action.sha256 is None:
            return False, f"Action {action.action_id} is not a dconf load."
        dconf_bin = env.available_tools.get("dconf")
        if not dconf_bin:
            return False, "'dconf' binary unavailable."
        if not env.dbus_session_available:
            return False, "Active D-Bus session bus unavailable."

        subpath = action.target.removeprefix("dconf:")
        try:
            payload = store.get_object(action.sha256, verify=True).decode("utf-8")
        except Exception as exc:
            return False, f"Failed reading dconf object for {action.target}: {exc}"

        assert self.runner is not None
        res = self.runner.run([dconf_bin, "load", subpath], stdin_text=payload, timeout_seconds=15.0)
        if res.returncode != 0:
            return False, f"dconf load {subpath} failed (exit {res.returncode}): {res.stderr.strip()}"
        return True, f"Loaded dconf subpath {subpath} (additive)."

    def verify_action(
        self,
        action: RestoreAction,
        env: EnvironmentInfo,
        store: LocalStore,
    ) -> tuple[bool, str]:
        if action.kind != RestoreActionKind.LOAD_DCONF or action.sha256 is None:
            return True, "Skipped verification for non-load action."
        dconf_bin = env.available_tools.get("dconf")
        if not dconf_bin:
            return False, "'dconf' binary unavailable for verification."
        subpath = action.target.removeprefix("dconf:")
        assert self.runner is not None
        res = self.runner.run([dconf_bin, "dump", subpath], timeout_seconds=10.0)
        if res.returncode != 0:
            return False, f"dconf verify dump {subpath} failed: {res.stderr.strip()}"
        expected = store.get_object(action.sha256, verify=True).decode("utf-8").strip()
        if expected and not res.stdout.strip():
            return False, f"dconf subpath {subpath} appears empty after load."
        return True, f"Verified readable dconf state for {subpath} (additive check)."
