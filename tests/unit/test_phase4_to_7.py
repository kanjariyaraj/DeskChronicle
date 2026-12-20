"""Tests for Phases 4-7: Git history, retention, drift, KDE/Xfce/WM adapters, migration, GUI."""

from __future__ import annotations

import importlib
import tempfile
import unittest
from pathlib import Path

from deskchronicle.adapters.compositors import HyprlandAdapter
from deskchronicle.adapters.gnome import GnomeAdapter
from deskchronicle.adapters.kde import KdePlasmaAdapter
from deskchronicle.adapters.xdg import GenericXdgAdapter
from deskchronicle.adapters.xfce import XfceAdapter
from deskchronicle.application.migration import preview_migration
from deskchronicle.application.service import DeskChronicleService
from deskchronicle.domain.models import EnvironmentInfo, RiskLevel
from deskchronicle.platform.system_snapshots import detect_system_snapshot_tools
from deskchronicle.storage.store import LocalStore
from tests.adapters.test_adapters import FakeDconfRunner


def _make_env(family: str, *, dbus: bool = True, tools: dict[str, str] | None = None) -> EnvironmentInfo:
    return EnvironmentInfo(
        os_id="cachyos",
        os_name="CachyOS",
        os_version="rolling",
        architecture="x86_64",
        desktop_raw=family.upper(),
        desktop_family=family,
        desktop_version="test",
        session_type="wayland",
        dbus_session_available=dbus,
        available_tools=tools or {},
    )


class TestPhases4To7(unittest.TestCase):
    def test_git_mirror_retention_and_live_drift(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            home = base / "home"
            gtk = home / ".config" / "gtk-3.0"
            gtk.mkdir(parents=True)
            cfg = gtk / "settings.ini"
            cfg.write_text("[Settings]\ngtk-theme-name=V1\n", encoding="utf-8")

            store = LocalStore(base / "store")
            svc = DeskChronicleService(
                store=store,
                home_dir=home,
                adapters=[GenericXdgAdapter(home_dir=home)],
                env_override=_make_env("gnome"),
            )
            s1 = svc.create_snapshot(name="s1", tags=["pinned"])
            cfg.write_text("[Settings]\ngtk-theme-name=V2\n", encoding="utf-8")
            s2 = svc.create_snapshot(name="s2")
            cfg.write_text("[Settings]\ngtk-theme-name=V3\n", encoding="utf-8")
            s3 = svc.create_snapshot(name="s3")

            # Live drift detects V3 vs s1 (V1) without adding a snapshot
            drift = svc.detect_drift(s1.snapshot_id)
            by_id = {c.component_id: c for c in drift.components}
            self.assertEqual(by_id["xdg:desktop-appearance"].change, "modified")
            self.assertEqual(len(svc.list_snapshots()), 3)

            # Optional local Git history mirror (no remote push)
            repo = base / "git-history"
            mirrored = svc.mirror_to_git(s3.snapshot_id, repo)
            self.assertFalse(mirrored["remote_pushed"])
            self.assertTrue((repo / ".git").is_dir())
            self.assertTrue((repo / "manifest.json").is_file())

            # Retention prune dry-run keeps s1 (pinned) + s3 (keep_last=1), marks s2 for delete
            dry = svc.prune_storage(keep_last=1, keep_tag="pinned", apply_changes=False)
            self.assertTrue(dry["dry_run"])
            self.assertIn(s1.snapshot_id, dry["snapshots_kept"])
            self.assertIn(s3.snapshot_id, dry["snapshots_kept"])
            self.assertEqual(dry["snapshots_to_delete"], [s2.snapshot_id])
            self.assertEqual(len(svc.list_snapshots()), 3)

            applied = svc.prune_storage(keep_last=1, keep_tag="pinned", apply_changes=True)
            self.assertEqual(applied["snapshots_deleted"], [s2.snapshot_id])
            self.assertEqual(len(svc.list_snapshots()), 2)
            self.assertTrue(store.verify_integrity()["ok"])

    def test_kde_xfce_and_hyprland_adapters(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            home = base / "home"
            store = LocalStore(base / "store")

            # KDE Plasma 6
            kde_cfg = home / ".config" / "kdeglobals"
            kde_cfg.parent.mkdir(parents=True)
            kde_cfg.write_text("[General]\nColorScheme=BreezeDark\n[Icons]\nTheme=Papirus\n", encoding="utf-8")
            kde_adapter = KdePlasmaAdapter(home_dir=home)
            kde_env = _make_env("kde")
            kde_comps, _ = kde_adapter.capture(kde_env, store)
            appearance = next(c for c in kde_comps if c.component_id == "kde:appearance")
            kde_cfg.write_text("[General]\nColorScheme=BreezeLight\n", encoding="utf-8")
            actions, warnings = kde_adapter.plan_restore(appearance, kde_env, store)
            self.assertEqual(actions[0].risk, RiskLevel.HIGH)
            self.assertTrue(any("caches .rc" in w for w in warnings))
            # Cross-DE blocked
            actions_cross, _ = kde_adapter.plan_restore(appearance, _make_env("gnome"), store)
            self.assertEqual(actions_cross[0].risk, RiskLevel.BLOCKED)

            # Xfce
            xfce_xml = home / ".config/xfce4/xfconf/xfce-perchannel-xml/xsettings.xml"
            xfce_xml.parent.mkdir(parents=True)
            xfce_xml.write_text("<channel name='xsettings'/>\n", encoding="utf-8")
            xfce_adapter = XfceAdapter(home_dir=home)
            xfce_comps, _ = xfce_adapter.capture(_make_env("xfce"), store)
            x_app = next(c for c in xfce_comps if c.component_id == "xfce:appearance")
            self.assertEqual(len(x_app.items), 1)

            # Hyprland
            hypr_cfg = home / ".config/hypr/hyprland.conf"
            hypr_cfg.parent.mkdir(parents=True)
            hypr_cfg.write_text("monitor=,preferred,auto,1\n", encoding="utf-8")
            hypr_adapter = HyprlandAdapter(home_dir=home)
            h_comps, _ = hypr_adapter.capture(_make_env("hyprland"), store)
            self.assertEqual(len(h_comps[0].items), 1)

    def test_cross_de_migration_preview_and_xfce_color_scheme(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = LocalStore(Path(tmp) / "store")
            runner = FakeDconfRunner(
                {
                    "/org/gnome/desktop/interface/": (
                        "[/]\ncolor-scheme='prefer-dark'\nicon-theme='Papirus'\nfont-name='Inter 11'\n"
                    ),
                    "/org/gnome/shell/": "[/]\nenabled-extensions=['dash-to-dock']\n",
                }
            )
            svc = DeskChronicleService(
                store=store,
                runner=runner,
                adapters=[GnomeAdapter(runner=runner)],
                env_override=_make_env("gnome", tools={"dconf": "/usr/bin/dconf"}),
            )
            snap = svc.create_snapshot(name="gnome-src")
            to_kde = preview_migration(store, snap, "kde")
            mapped_kde = {m["source_key"]: m["suggested_value"] for m in to_kde["mappings"]}
            self.assertEqual(mapped_kde["gnome:interface/color-scheme"], "BreezeDark")
            self.assertTrue(any(s["component_id"] == "gnome:shell" for s in to_kde["skipped"]))

            to_xfce = preview_migration(store, snap, "xfce")
            mapped_xfce = {m["source_key"]: m["suggested_value"] for m in to_xfce["mappings"]}
            # Regression check: Xfce must NOT get "BreezeDark"
            self.assertEqual(mapped_xfce["gnome:interface/color-scheme"], "prefer-dark")

    def test_system_snapshots_and_gui_import(self) -> None:
        info = detect_system_snapshot_tools()
        self.assertTrue(info["read_only_check"])
        self.assertIn("snapper", info)
        self.assertIn("timeshift", info)

        gui_mod = importlib.import_module("deskchronicle.gui.app")
        self.assertTrue(callable(gui_mod.launch_gui))


if __name__ == "__main__":
    unittest.main()
