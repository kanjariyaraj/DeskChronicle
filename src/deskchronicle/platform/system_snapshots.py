"""Read-only awareness of host system snapshot tools (Snapper / Timeshift)."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any


def detect_system_snapshot_tools() -> dict[str, Any]:
    """Report presence of Snapper/Timeshift without invoking sudo or altering system state."""
    snapper_bin = shutil.which("snapper")
    timeshift_bin = shutil.which("timeshift")
    snapper_configs_dir = Path("/etc/snapper/configs")
    snapper_configs: list[str] = []
    if snapper_configs_dir.is_dir():
        try:
            snapper_configs = sorted(p.name for p in snapper_configs_dir.iterdir() if p.is_file())
        except PermissionError:
            snapper_configs = []

    return {
        "read_only_check": True,
        "snapper": {
            "installed": snapper_bin is not None,
            "path": snapper_bin,
            "configs_visible": snapper_configs,
            "note": (
                "DeskChronicle never performs privileged Snapper rollbacks; "
                "use Snapper separately for full OS snapshots."
            ),
        },
        "timeshift": {
            "installed": timeshift_bin is not None,
            "path": timeshift_bin,
            "note": (
                "Timeshift protects system files and excludes ordinary /home state by default."
            ),
        },
    }
