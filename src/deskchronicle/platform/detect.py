"""Read-only OS, desktop environment, session, and tool detection."""

from __future__ import annotations

import os
import platform
import shutil
from collections.abc import Mapping
from pathlib import Path

from deskchronicle.domain.models import EnvironmentInfo
from deskchronicle.security.process import SafeRunner, SubprocessRunner

PROBED_TOOLS: tuple[str, ...] = (
    "dconf",
    "gsettings",
    "gnome-shell",
    "kreadconfig6",
    "kwriteconfig6",
    "kreadconfig5",
    "xfconf-query",
    "git",
    "flatpak",
    "snapper",
    "timeshift",
    "gpg",
    "age",
)


def _parse_os_release(path: Path = Path("/etc/os-release")) -> tuple[str, str, str]:
    os_id = "unknown"
    os_name = "Unknown Linux"
    os_version = "unknown"
    try:
        content = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return os_id, os_name, os_version

    fields: dict[str, str] = {}
    for line in content.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        fields[key.strip()] = val.strip().strip('"').strip("'")

    os_id = fields.get("ID", os_id)
    os_name = fields.get("PRETTY_NAME") or fields.get("NAME") or os_name
    os_version = fields.get("VERSION_ID") or fields.get("BUILD_ID") or os_version
    return os_id, os_name, os_version


def _normalize_desktop_family(raw: str) -> str:
    lowered = raw.lower()
    for key in (
        "gnome",
        "kde",
        "plasma",
        "xfce",
        "cinnamon",
        "mate",
        "budgie",
        "lxqt",
        "hyprland",
        "sway",
        "niri",
        "i3",
        "cosmic",
        "pantheon",
        "deepin",
    ):
        if key in lowered:
            return "kde" if key == "plasma" else key
    return "unknown" if not raw else lowered.split(":")[0]


def _detect_desktop_version(
    desktop_family: str,
    available_tools: Mapping[str, str],
    runner: SafeRunner,
) -> str:
    if desktop_family == "gnome" and "gnome-shell" in available_tools:
        res = runner.run([available_tools["gnome-shell"], "--version"], timeout_seconds=5.0)
        if res.returncode == 0 and res.stdout.strip():
            return res.stdout.strip()
    return "unknown"


def detect_environment(
    *,
    env: Mapping[str, str] | None = None,
    runner: SafeRunner | None = None,
    os_release_path: Path = Path("/etc/os-release"),
    probe_tools: bool = True,
) -> EnvironmentInfo:
    """Detect current Linux environment without modifying any user state."""
    environ = env if env is not None else os.environ
    active_runner = runner if runner is not None else SubprocessRunner()

    os_id, os_name, os_version = _parse_os_release(os_release_path)
    arch = platform.machine() or "unknown"

    desktop_raw = (
        environ.get("XDG_CURRENT_DESKTOP")
        or environ.get("DESKTOP_SESSION")
        or "unknown"
    )
    desktop_family = _normalize_desktop_family(desktop_raw)

    session_type = environ.get("XDG_SESSION_TYPE", "").lower()
    if not session_type:
        if environ.get("WAYLAND_DISPLAY"):
            session_type = "wayland"
        elif environ.get("DISPLAY"):
            session_type = "x11"
        else:
            session_type = "unknown"

    dbus_available = bool(environ.get("DBUS_SESSION_BUS_ADDRESS"))

    tools: dict[str, str] = {}
    if probe_tools:
        for name in PROBED_TOOLS:
            found = shutil.which(name)
            if found:
                tools[name] = found

    desktop_version = _detect_desktop_version(desktop_family, tools, active_runner)

    return EnvironmentInfo(
        os_id=os_id,
        os_name=os_name,
        os_version=os_version,
        architecture=arch,
        desktop_raw=desktop_raw,
        desktop_family=desktop_family,
        desktop_version=desktop_version,
        session_type=session_type,
        dbus_session_available=dbus_available,
        available_tools=tools,
    )
