"""Allowlisted config adapters for Hyprland, Sway, Niri, i3, and Cinnamon."""

from __future__ import annotations

from pathlib import Path

from deskchronicle.adapters.xdg import GenericXdgAdapter
from deskchronicle.domain.models import AdapterCapabilityReport, CapabilityStatus, EnvironmentInfo


class _ScopedDesktopFileAdapter(GenericXdgAdapter):
    """Reuses GenericXdgAdapter's verified safety logic for a specific DE/WM family."""

    target_family: str = ""

    def detect(self, env: EnvironmentInfo) -> bool:
        return env.desktop_family == self.target_family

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


class HyprlandAdapter(_ScopedDesktopFileAdapter):
    adapter_id = "hyprland"
    display_name = "Hyprland (config files)"
    target_family = "hyprland"
    requires_restart_or_logout = "Run 'hyprctl reload' after restoring config files."
    known_limitations = (
        "Only main allowlisted config files are captured (no autostart scripts).",
        "Monitor lines are often hardware-specific; review before moving machines.",
        "Live Hyprland restore verification is pending.",
    )

    def __init__(self, *, home_dir: Path | None = None) -> None:
        super().__init__(
            home_dir=home_dir,
            allowlist=(
                (
                    "hyprland:config",
                    "Hyprland primary configuration files",
                    (".config/hypr/hyprland.conf", ".config/hypr/hyprpaper.conf", ".config/hypr/hyprlock.conf"),
                ),
            ),
        )


class SwayAdapter(_ScopedDesktopFileAdapter):
    adapter_id = "sway"
    display_name = "Sway (config files)"
    target_family = "sway"
    requires_restart_or_logout = "Reload Sway after restoring config files."
    known_limitations = (
        "Only .config/sway/config is captured by default; included external scripts are skipped.",
        "Live Sway restore verification is pending.",
    )

    def __init__(self, *, home_dir: Path | None = None) -> None:
        super().__init__(
            home_dir=home_dir,
            allowlist=(("sway:config", "Sway compositor config", (".config/sway/config",)),),
        )


class NiriAdapter(_ScopedDesktopFileAdapter):
    adapter_id = "niri"
    display_name = "Niri (KDL config)"
    target_family = "niri"
    requires_restart_or_logout = "Niri auto-reloads config.kdl when changed."
    known_limitations = (
        "Only .config/niri/config.kdl is captured by default.",
        "Live Niri restore verification is pending.",
    )

    def __init__(self, *, home_dir: Path | None = None) -> None:
        super().__init__(
            home_dir=home_dir,
            allowlist=(("niri:config", "Niri compositor KDL config", (".config/niri/config.kdl",)),),
        )


class I3Adapter(_ScopedDesktopFileAdapter):
    adapter_id = "i3"
    display_name = "i3 (X11 config)"
    target_family = "i3"
    requires_restart_or_logout = "Reload i3 after restoring config files."
    known_limitations = (
        "Only .config/i3/config is captured by default.",
        "Live i3 restore verification is pending.",
    )

    def __init__(self, *, home_dir: Path | None = None) -> None:
        super().__init__(
            home_dir=home_dir,
            allowlist=(("i3:config", "i3 window manager config", (".config/i3/config",)),),
        )


class CinnamonAdapter(_ScopedDesktopFileAdapter):
    adapter_id = "cinnamon"
    display_name = "Cinnamon (GTK/XDG files)"
    target_family = "cinnamon"
    requires_restart_or_logout = "dconf support for Cinnamon is planned; GTK files captured only."
    known_limitations = (
        "Cinnamon dconf subtree capture is not implemented yet; only GTK/appearance files.",
        "Live Cinnamon restore verification is pending.",
    )

    def __init__(self, *, home_dir: Path | None = None) -> None:
        super().__init__(
            home_dir=home_dir,
            allowlist=(
                (
                    "cinnamon:appearance",
                    "Cinnamon GTK appearance config files",
                    (".config/gtk-3.0/settings.ini", ".config/gtk-4.0/settings.ini"),
                ),
            ),
        )
