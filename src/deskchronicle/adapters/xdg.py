"""Generic XDG allowlisted user configuration adapter."""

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

# Strictly allowlisted, low-risk desktop customization files (relative to $HOME).
DEFAULT_XDG_ALLOWLIST: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    (
        "xdg:user-dirs",
        "XDG user directory definitions and locale",
        (".config/user-dirs.dirs", ".config/user-dirs.locale"),
    ),
    (
        "xdg:desktop-appearance",
        "GTK 3/4, fontconfig, and MIME association preferences",
        (
            ".config/gtk-3.0/settings.ini",
            ".config/gtk-3.0/gtk.css",
            ".config/gtk-4.0/settings.ini",
            ".config/gtk-4.0/gtk.css",
            ".config/fontconfig/fonts.conf",
            ".config/mimeapps.list",
        ),
    ),
)

MAX_CAPTURE_FILE_BYTES = 10 * 1024 * 1024  # 10 MiB safety cap per config file


def _is_likely_text(data: bytes) -> bool:
    if b"\x00" in data[:4096]:
        return False
    try:
        data[:4096].decode("utf-8")
        return True
    except UnicodeDecodeError:
        return False


def _action_id(component_id: str, target: str) -> str:
    return hashlib.sha256(f"{component_id}:{target}".encode()).hexdigest()[:12]


class GenericXdgAdapter(DesktopAdapter):
    """Safely captures and restores strictly allowlisted XDG desktop config files."""

    adapter_id = "xdg"
    display_name = "Generic XDG Desktop Files"
    required_binaries = ()
    requires_dbus_session = False
    requires_restart_or_logout = "GTK/font changes may require restarting running apps."
    known_limitations = (
        "Only explicitly allowlisted low-risk config files are captured by default.",
        "Symlinks pointing outside $HOME and sensitive paths are always skipped.",
        "Does not capture large binary theme/icon/wallpaper archives in MVP.",
    )

    def __init__(
        self,
        *,
        home_dir: Path | None = None,
        allowlist: tuple[tuple[str, str, tuple[str, ...]], ...] = DEFAULT_XDG_ALLOWLIST,
    ) -> None:
        super().__init__(home_dir=home_dir)
        self._allowlist = allowlist

    def detect(self, env: EnvironmentInfo) -> bool:
        return True

    def capabilities(self, env: EnvironmentInfo) -> AdapterCapabilityReport:
        return AdapterCapabilityReport(
            adapter_id=self.adapter_id,
            display_name=self.display_name,
            detected=True,
            detection=CapabilityStatus.EXPERIMENTAL,
            inventory=CapabilityStatus.EXPERIMENTAL,
            capture=CapabilityStatus.EXPERIMENTAL,
            diff=CapabilityStatus.EXPERIMENTAL,
            restore_plan=CapabilityStatus.EXPERIMENTAL,
            restore_apply=CapabilityStatus.EXPERIMENTAL,
            verify=CapabilityStatus.EXPERIMENTAL,
            rollback=CapabilityStatus.EXPERIMENTAL,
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
        components: list[SnapshotComponent] = []
        secret_warnings: list[SecretWarning] = []

        for comp_id, description, rel_paths in self._allowlist:
            if selected_components is not None and comp_id not in selected_components:
                continue
            items: list[CapturedItem] = []
            skipped: list[str] = []
            warnings: list[str] = []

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
                    stat_info = os.stat(safe_path)
                    if stat_info.st_size > MAX_CAPTURE_FILE_BYTES:
                        skipped.append(
                            f"{rel_path}: exceeds {MAX_CAPTURE_FILE_BYTES} byte limit"
                        )
                        continue
                    data = safe_path.read_bytes()
                except (PolicyError, ValidationError, OSError) as exc:
                    skipped.append(f"{rel_path}: {exc}")
                    continue

                findings = scan_bytes_for_secrets(rel_path, data)
                if findings:
                    secret_warnings.extend(findings)
                    warnings.append(
                        f"{rel_path}: potential secret pattern detected (review before sharing)"
                    )

                digest, size_bytes = store.put_object(data)
                items.append(
                    CapturedItem(
                        key=rel_path,
                        kind="file",
                        sha256=digest,
                        size_bytes=size_bytes,
                        mode=sanitize_file_mode(stat_info.st_mode),
                        is_text=_is_likely_text(data),
                        portable=True,
                    )
                )

            components.append(
                SnapshotComponent(
                    component_id=comp_id,
                    adapter_id=self.adapter_id,
                    category="xdg-files",
                    description=description,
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

        for item in component.items:
            aid = _action_id(component.component_id, item.key)
            if item.kind != "file":
                actions.append(
                    RestoreAction(
                        action_id=aid,
                        component_id=component.component_id,
                        adapter_id=self.adapter_id,
                        kind=RestoreActionKind.SKIP,
                        target=item.key,
                        sha256=item.sha256,
                        mode=sanitize_file_mode(item.mode),
                        risk=RiskLevel.MEDIUM,
                        reason=f"Unsupported item kind for XDG adapter: {item.kind}",
                        size_bytes=item.size_bytes,
                    )
                )
                continue

            try:
                if is_sensitive_path(item.key, extra_deny_patterns):
                    raise PolicyError("Target path is blocked by sensitive-path policy.")
                target_path = resolve_safe_target(self.home_dir, item.key)
            except (PolicyError, ValidationError) as exc:
                actions.append(
                    RestoreAction(
                        action_id=aid,
                        component_id=component.component_id,
                        adapter_id=self.adapter_id,
                        kind=RestoreActionKind.SKIP,
                        target=item.key,
                        sha256=item.sha256,
                        mode=sanitize_file_mode(item.mode),
                        risk=RiskLevel.BLOCKED,
                        reason=f"Safety check rejected target: {exc}",
                        size_bytes=item.size_bytes,
                    )
                )
                warnings.append(f"Blocked unsafe restore target: {item.key} ({exc})")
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
                        mode=sanitize_file_mode(item.mode),
                        risk=RiskLevel.BLOCKED,
                        reason="Missing content object in local store.",
                        size_bytes=item.size_bytes,
                    )
                )
                continue

            if target_path.exists():
                try:
                    existing_hash = sha256_bytes(target_path.read_bytes())
                except OSError:
                    existing_hash = None
                if existing_hash == item.sha256:
                    actions.append(
                        RestoreAction(
                            action_id=aid,
                            component_id=component.component_id,
                            adapter_id=self.adapter_id,
                            kind=RestoreActionKind.SKIP,
                            target=item.key,
                            sha256=item.sha256,
                            mode=sanitize_file_mode(item.mode),
                            risk=RiskLevel.LOW,
                            reason="Target already matches snapshot content.",
                            size_bytes=item.size_bytes,
                        )
                    )
                    continue
                reason = "Replace existing file atomically (pre-restore checkpoint created first)."
                risk = RiskLevel.MEDIUM
            else:
                reason = "Create missing config file atomically."
                risk = RiskLevel.LOW

            actions.append(
                RestoreAction(
                    action_id=aid,
                    component_id=component.component_id,
                    adapter_id=self.adapter_id,
                    kind=RestoreActionKind.WRITE_FILE,
                    target=item.key,
                    sha256=item.sha256,
                    mode=sanitize_file_mode(item.mode),
                    risk=risk,
                    reason=reason,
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
        if action.kind != RestoreActionKind.WRITE_FILE or action.sha256 is None:
            return False, f"Action {action.action_id} is not writable."
        try:
            target_path = resolve_safe_target(self.home_dir, action.target)
            payload = store.get_object(action.sha256, verify=True)
            atomic_write_bytes(target_path, payload, mode=sanitize_file_mode(action.mode))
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
            target_path = resolve_safe_target(self.home_dir, action.target)
            if not target_path.is_file():
                return False, f"Expected file missing after apply: {action.target}"
            actual = sha256_bytes(target_path.read_bytes())
            if actual != action.sha256:
                return False, f"Hash mismatch after apply for {action.target}"
            return True, f"Verified SHA-256 for {action.target}."
        except Exception as exc:
            return False, f"Verification error for {action.target}: {exc}"
