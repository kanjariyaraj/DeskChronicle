"""Rule-based cross-DE migration preview with explicit confidence levels."""

from __future__ import annotations

import configparser
from typing import Any

from deskchronicle.domain.models import Snapshot
from deskchronicle.storage.store import LocalStore


def _parse_gnome_interface(raw_ini: str) -> dict[str, str]:
    values: dict[str, str] = {}
    parser = configparser.ConfigParser(interpolation=None)
    parser.read_string(raw_ini)
    if parser.has_section("/"):
        for k, v in parser.items("/"):
            values[k] = v.strip("'\"")
    return values


def _parse_kde_globals(raw_ini: str) -> dict[str, str]:
    values: dict[str, str] = {}
    parser = configparser.ConfigParser(interpolation=None)
    parser.read_string(raw_ini)
    if parser.has_section("Icons") and parser.has_option("Icons", "Theme"):
        values["icon-theme"] = parser.get("Icons", "Theme")
    if parser.has_section("General") and parser.has_option("General", "ColorScheme"):
        values["color-scheme-hint"] = parser.get("General", "ColorScheme")
    if parser.has_section("General") and parser.has_option("General", "font"):
        values["font-name"] = parser.get("General", "font")
    return values


def preview_migration(
    store: LocalStore,
    snapshot: Snapshot,
    target_desktop: str,
) -> dict[str, Any]:
    """Generate a read-only semantic migration report with honest confidence ratings."""
    target = target_desktop.strip().lower()
    source = snapshot.environment.desktop_family
    mappings: list[dict[str, str]] = []
    skipped: list[dict[str, str]] = []

    if source == target:
        return {
            "source_desktop": source,
            "target_desktop": target,
            "mappings": [],
            "skipped": [],
            "note": "Source and target desktops match; use 'restore plan' instead of migration.",
        }

    for comp in snapshot.components:
        if comp.component_id == "gnome:interface" and target in ("kde", "xfce"):
            for item in comp.items:
                parsed = _parse_gnome_interface(
                    store.get_object(item.sha256, verify=True).decode("utf-8", errors="replace")
                )
                if "color-scheme" in parsed:
                    val = parsed["color-scheme"]
                    if target == "kde":
                        mapped = "BreezeDark" if "dark" in val else "BreezeLight"
                    else:
                        mapped = val
                    mappings.append(
                        {
                            "source_key": "gnome:interface/color-scheme",
                            "source_value": val,
                            "target_key": (
                                "kdeglobals:[General]/ColorScheme"
                                if target == "kde"
                                else "xsettings:/Net/ThemeName"
                            ),
                            "suggested_value": mapped,
                            "confidence": "approximate",
                            "reason": "Theme naming differs across desktop environments.",
                        }
                    )
                if "icon-theme" in parsed:
                    mappings.append(
                        {
                            "source_key": "gnome:interface/icon-theme",
                            "source_value": parsed["icon-theme"],
                            "target_key": (
                                "kdeglobals:[Icons]/Theme"
                                if target == "kde"
                                else "xsettings:/Net/IconThemeName"
                            ),
                            "suggested_value": parsed["icon-theme"],
                            "confidence": "medium",
                            "reason": "Requires the same icon theme package to be installed on target.",
                        }
                    )
                if "font-name" in parsed:
                    mappings.append(
                        {
                            "source_key": "gnome:interface/font-name",
                            "source_value": parsed["font-name"],
                            "target_key": (
                                "kdeglobals:[General]/font"
                                if target == "kde"
                                else "xsettings:/Gtk/FontName"
                            ),
                            "suggested_value": parsed["font-name"],
                            "confidence": "approximate",
                            "reason": "Font format string differs between Pango/GNOME and Qt/Xfce.",
                        }
                    )
        elif comp.component_id == "kde:appearance" and target in ("gnome", "xfce"):
            for item in comp.items:
                if item.key.endswith("kdeglobals"):
                    parsed = _parse_kde_globals(
                        store.get_object(item.sha256, verify=True).decode("utf-8", errors="replace")
                    )
                    if "icon-theme" in parsed:
                        mappings.append(
                            {
                                "source_key": "kdeglobals:[Icons]/Theme",
                                "source_value": parsed["icon-theme"],
                                "target_key": (
                                    "gnome:interface/icon-theme"
                                    if target == "gnome"
                                    else "xsettings:/Net/IconThemeName"
                                ),
                                "suggested_value": parsed["icon-theme"],
                                "confidence": "medium",
                                "reason": "Requires matching icon theme installed on target.",
                            }
                        )
                    if "color-scheme-hint" in parsed:
                        dark = "dark" in parsed["color-scheme-hint"].lower()
                        mappings.append(
                            {
                                "source_key": "kdeglobals:[General]/ColorScheme",
                                "source_value": parsed["color-scheme-hint"],
                                "target_key": (
                                    "gnome:interface/color-scheme"
                                    if target == "gnome"
                                    else "xsettings:/Net/ThemeName"
                                ),
                                "suggested_value": "prefer-dark" if dark else "default",
                                "confidence": "approximate",
                                "reason": "Mapped light/dark intent only.",
                            }
                        )
        elif comp.component_id.startswith(("gnome:shell", "gnome:wm", "kde:panel", "kde:wm", "xfce:desktop")):
            skipped.append(
                {
                    "component_id": comp.component_id,
                    "reason": (
                        "Panels, widgets, shell extensions, and window-manager keybindings "
                        "do not have safe 1:1 semantic equivalents across desktop environments."
                    ),
                }
            )
        elif comp.category == "xdg-files":
            mappings.append(
                {
                    "source_key": comp.component_id,
                    "source_value": f"{len(comp.items)} file(s)",
                    "target_key": comp.component_id,
                    "suggested_value": "copy via restore plan after review",
                    "confidence": "high",
                    "reason": "Standard XDG config files are generally shared across desktops.",
                }
            )

    return {
        "source_desktop": source,
        "target_desktop": target,
        "read_only_preview": True,
        "mappings": mappings,
        "skipped": skipped,
        "note": (
            "Cross-DE migration is preview-only. Review each approximate mapping and "
            "verify required themes/fonts are installed before applying manually."
        ),
    }
