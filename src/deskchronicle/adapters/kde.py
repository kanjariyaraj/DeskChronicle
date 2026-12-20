"""KDE Plasma 6 KConfig adapter with live-session overwrite warnings."""

from __future__ import annotations

import hashlib
import os
from pathlib import Path

from deskchronicle.adapters.base import DesktopAdapter
from deskchronicle.domain.models import (
    AdapterCapabilityReport,
    CapabilityStatus,
    CapturedItem,
    EnvironmentInfo,
    PolicyError,
    RestoreAction,
    RestoreActionKind,
    RiskLevel,
    SecretWarning,
    SnapshotComponent,
    ValidationError,
)
from deskchronicle.security.paths import (
    ensure_regular_file_no_escape,
    resolve_safe_target,
    sanitize_file_mode,
)
from deskchronicle.security.policy import is_sensitive_path, scan_bytes_for_secrets
from deskchronicle.storage.store import LocalStore, atomic_write_bytes, sha256_bytes

DEFAULT_KDE_COMPONENTS: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    (
        "kde:appearance",
        "KDE global colors, fonts, icons, and Plasma theme configuration",
        (".config/kdeglobals", ".config/plasmarc"),
    ),
    (
        "kde:wm-input",
        "KWin window manager, shortcuts, and input settings (review on new hardware)",
        (".config/kwinrc", ".config/kcminputrc", ".config/kglobalshortcutsrc"),
    ),
    (
        "kde:panel-layout",
        "Plasma desktop panel and widget layout configuration (not widget code)",
        (".config/plasma-org.kde.plasma.desktop-appletsrc",),
    ),
)

MAX_KDE_FILE_BYTES = 10 * 1024 * 1024


def _action_id(component_id: str, target: str) -> str:
    return hashlib.sha256(f"{component_id}:{target}".encode()).hexdigest()[:12]


class KdePlasmaAdapter(DesktopAdapter):
    """Captures and restores allowlisted KDE Plasma 6 KConfig (.rc) files."""

    adapter_id = "kde"
    display_name = "KDE Plasma 6 (KConfig)"
    required_binaries = ()
    requires_dbus_session = False
    requires_restart_or_logout = (
        "KDE Plasma caches .rc files in memory; restore from a TTY or log out before applying."
    )
    known_limitations = (
        "Overwriting KConfig files during an active Plasma session can be reverted on logout.",
        "Panel/applet layouts reference monitor IDs and installed widget IDs.",
        "Does not capture KWallet databases or third-party plasmoid code.",
        "Live Plasma 6 VM restore verification is pending.",
    )

    def __init__(
        self,
        *,
        home_dir: Path | None = None,
        components: tuple[tuple[str, str, tuple[str, ...]], ...] = DEFAULT_KDE_COMPONENTS,
    ) -> None:
        super().__init__(home_dir=home_dir)
        self._components = components

    def detect(self, env: EnvironmentInfo) -> bool:
        return env.desktop_family == "kde"

    def capabilities(self, env: EnvironmentInfo) -> AdapterCapabilityReport:
        detected = self.detect(env)
        status = CapabilityStatus.EXPERIMENTAL if detected else CapabilityStatus.UNSUPPORTED
        return AdapterCapabilityReport(
            adapter_id=self.adapter_id,
            display_name=self.display_name,
            detected=detected,
            detection=status,
            inventory=status,
            capture=status,
            diff=status,
            restore_plan=status,
            restore_apply=status,
            verify=status,
            rollback=status,
            requires_dbus_session=False,
            requires_restart_or_logout=self.requires_restart_or_logout,
            required_binaries=(),
            missing_binaries=(),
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

        for comp_id, desc, rel_paths in self._components:
            if selected_components is not None and comp_id not in selected_components:
                continue
            items: list[CapturedItem] = []
            skipped: list[str] = []
            warnings: list[str] = []
            portable = comp_id == "kde:appearance"

            for rel_path in rel_paths:
                if is_sensitive_path(rel_path, extra_deny_patterns):
                    skipped.append(f"{rel_path}: excluded by sensitive-path policy")
                    continue
                candidate = self.home_dir / rel_path
                if not candidate.exists() and not candidate.is_symlink():
                    skipped.append(f"{rel_path}: not present")
                    continue
                try:
                    safe_path = ensure_regular_file_no_escape(self.home_dir, rel_path)
                    st = os.stat(safe_path)
                    if st.st_size > MAX_KDE_FILE_BYTES:
                        skipped.append(f"{rel_path}: exceeds {MAX_KDE_FILE_BYTES} byte limit")
                        continue
                    data = safe_path.read_bytes()
                except (PolicyError, ValidationError, OSError) as exc:
                    skipped.append(f"{rel_path}: {exc}")
                    continue

                findings = scan_bytes_for_secrets(rel_path, data)
                if findings:
                    secret_warnings.extend(findings)
                    warnings.append(f"{rel_path}: potential secret pattern detected")

                digest, size_bytes = store.put_object(data)
                items.append(
                    CapturedItem(
                        key=rel_path,
                        kind="file",
                        sha256=digest,
                        size_bytes=size_bytes,
                        mode=sanitize_file_mode(st.st_mode),
                        is_text=True,
                        portable=portable,
                    )
                )

            components.append(
                SnapshotComponent(
                    component_id=comp_id,
                    adapter_id=self.adapter_id,
                    category="kconfig",
                    description=desc,
                    items=tuple(items),
                    skipped=tuple(skipped),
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

        if env.desktop_family == "kde" and env.session_type in ("wayland", "x11"):
            warnings.append(
                "Active KDE Plasma session detected: Plasma caches .rc files in memory and may "
                "overwrite restored settings on logout. Restore from a TTY when possible."
            )

        for item in component.items:
            aid = _action_id(component.component_id, item.key)
            if env.desktop_family != "kde":
                actions.append(
                    RestoreAction(
                        aid,
                        component.component_id,
                        self.adapter_id,
                        RestoreActionKind.SKIP,
                        item.key,
                        item.sha256,
                        sanitize_file_mode(item.mode),
                        RiskLevel.BLOCKED,
                        "Cross-DE KConfig restore is blocked without explicit migration.",
                        item.size_bytes,
                    )
                )
                continue
            try:
                if is_sensitive_path(item.key, extra_deny_patterns):
                    raise PolicyError("Target path blocked by sensitive-path policy.")
                target_path = resolve_safe_target(self.home_dir, item.key)
            except (PolicyError, ValidationError) as exc:
                actions.append(
                    RestoreAction(
                        aid,
                        component.component_id,
                        self.adapter_id,
                        RestoreActionKind.SKIP,
                        item.key,
                        item.sha256,
                        sanitize_file_mode(item.mode),
                        RiskLevel.BLOCKED,
                        f"Safety check rejected target: {exc}",
                        item.size_bytes,
                    )
                )
                continue

            if not store.has_object(item.sha256):
                actions.append(
                    RestoreAction(
                        aid,
                        component.component_id,
                        self.adapter_id,
                        RestoreActionKind.SKIP,
                        item.key,
                        item.sha256,
                        sanitize_file_mode(item.mode),
                        RiskLevel.BLOCKED,
                        "Missing content object in local store.",
                        item.size_bytes,
                    )
                )
                continue

            if target_path.exists() and sha256_bytes(target_path.read_bytes()) == item.sha256:
                actions.append(
                    RestoreAction(
                        aid,
                        component.component_id,
                        self.adapter_id,
                        RestoreActionKind.SKIP,
                        item.key,
                        item.sha256,
                        sanitize_file_mode(item.mode),
                        RiskLevel.LOW,
                        "Target already matches snapshot content.",
                        item.size_bytes,
                    )
                )
                continue

            risk = (
                RiskLevel.HIGH
                if env.session_type in ("wayland", "x11") and target_path.exists()
                else RiskLevel.MEDIUM
            )
            actions.append(
                RestoreAction(
                    aid,
                    component.component_id,
                    self.adapter_id,
                    RestoreActionKind.WRITE_FILE,
                    item.key,
                    item.sha256,
                    sanitize_file_mode(item.mode),
                    risk,
                    "Replace KConfig file atomically (prefer TTY/offline restore on Plasma).",
                    item.size_bytes,
                )
            )
        return actions, warnings

    def apply_action(
        self,
        action: RestoreAction,
        env: EnvironmentInfo,
        store: LocalStore,
    ) -> tuple[bool, str]:
        if action.kind != RestoreActionKind.WRITE_FILE or action.sha256 is None:
            return False, f"Action {action.action_id} is not writable."
        try:
            target = resolve_safe_target(self.home_dir, action.target)
            payload = store.get_object(action.sha256, verify=True)
            atomic_write_bytes(target, payload, mode=sanitize_file_mode(action.mode))
            return True, f"Wrote {action.target} atomically."
        except Exception as exc:
            return False, f"Failed writing {action.target}: {exc}"

    def verify_action(
        self,
        action: RestoreAction,
        env: EnvironmentInfo,
        store: LocalStore,
    ) -> tuple[bool, str]:
        if action.kind != RestoreActionKind.WRITE_FILE or action.sha256 is None:
            return True, "Skipped verification for non-write action."
        try:
            target = resolve_safe_target(self.home_dir, action.target)
            if not target.is_file():
                return False, f"Missing file after apply: {action.target}"
            if sha256_bytes(target.read_bytes()) != action.sha256:
                return False, f"Hash mismatch after apply for {action.target}"
            return True, f"Verified SHA-256 for {action.target}."
        except Exception as exc:
            return False, f"Verification error for {action.target}: {exc}"
