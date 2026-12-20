"""End-to-end integration tests for snapshot, diff, restore, rollback, and CLI."""

from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from deskchronicle.adapters.gnome import GnomeAdapter
from deskchronicle.adapters.xdg import GenericXdgAdapter
from deskchronicle.application.service import DeskChronicleService
from deskchronicle.cli.main import main as cli_main
from deskchronicle.domain.models import TransactionStatus
from deskchronicle.storage.store import LocalStore
from tests.adapters.test_adapters import FakeDconfRunner, _gnome_env


class TestEndToEndWorkflow(unittest.TestCase):
    def test_snapshot_diff_restore_and_recover(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            home = base / "home"
            store = LocalStore(base / "store")
            gtk_dir = home / ".config" / "gtk-3.0"
            gtk_dir.mkdir(parents=True)
            settings = gtk_dir / "settings.ini"
            settings.write_text("[Settings]\ngtk-theme-name=Adwaita\n", encoding="utf-8")

            runner = FakeDconfRunner(
                {"/org/gnome/desktop/interface/": "[/]\ncolor-scheme='prefer-dark'\n"}
            )
            svc = DeskChronicleService(
                store=store,
                home_dir=home,
                runner=runner,
                adapters=[
                    GenericXdgAdapter(home_dir=home),
                    GnomeAdapter(home_dir=home, runner=runner),
                ],
                env_override=_gnome_env(),
            )

            snap1 = svc.create_snapshot(name="baseline", note="initial")
            self.assertEqual(store.verify_integrity()["ok"], True)

            # Mutate desktop state
            settings.write_text("[Settings]\ngtk-theme-name=Breeze\n", encoding="utf-8")
            runner.state["/org/gnome/desktop/interface/"] = "[/]\ncolor-scheme='default'\n"
            snap2 = svc.create_snapshot(name="after-tweak")

            # Diff shows modifications
            diff_res = svc.diff(snap1.snapshot_id, snap2.snapshot_id)
            by_id = {c.component_id: c for c in diff_res.components}
            self.assertEqual(by_id["xdg:desktop-appearance"].change, "modified")
            self.assertEqual(by_id["gnome:interface"].change, "modified")
            self.assertIn("Adwaita", by_id["xdg:desktop-appearance"].item_diffs[0].unified_diff or "")

            # Selective restore of XDG only leaves GNOME state untouched
            plan = svc.plan_restore(snap1.snapshot_id, selected_components=["xdg:desktop-appearance"])
            self.assertFalse(plan.blocked)
            tx = svc.apply_restore_plan(plan.plan_id)
            self.assertEqual(tx.status, TransactionStatus.VERIFIED)
            self.assertIsNotNone(tx.checkpoint_snapshot_id)
            self.assertIn("Adwaita", settings.read_text(encoding="utf-8"))
            self.assertIn("default", runner.state["/org/gnome/desktop/interface/"])

            # Verify transaction now
            verify_report = svc.verify_transaction(tx.transaction_id)
            self.assertTrue(verify_report["verified_now"])

            # Recover rolls back to the pre-restore state ("Breeze")
            recover_tx = svc.recover_transaction(tx.transaction_id)
            self.assertEqual(recover_tx.status, TransactionStatus.VERIFIED)
            self.assertIn("Breeze", settings.read_text(encoding="utf-8"))

    def test_automatic_rollback_on_failure(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            home = base / "home"
            store = LocalStore(base / "store")
            gtk_dir = home / ".config" / "gtk-3.0"
            gtk_dir.mkdir(parents=True)
            settings = gtk_dir / "settings.ini"
            settings.write_text("[Settings]\ngtk-theme-name=Original\n", encoding="utf-8")

            runner = FakeDconfRunner(
                {"/org/gnome/desktop/interface/": "[/]\ncolor-scheme='prefer-dark'\n"},
                fail_load=False,
            )
            svc = DeskChronicleService(
                store=store,
                home_dir=home,
                runner=runner,
                adapters=[
                    GenericXdgAdapter(home_dir=home),
                    GnomeAdapter(home_dir=home, runner=runner),
                ],
                env_override=_gnome_env(),
            )
            snap1 = svc.create_snapshot(name="snap1")

            # Change file AND make dconf load fail during restore
            settings.write_text("[Settings]\ngtk-theme-name=Current\n", encoding="utf-8")
            runner.fail_load = True

            plan = svc.plan_restore(snap1.snapshot_id)
            tx = svc.apply_restore_plan(plan.plan_id)

            self.assertEqual(tx.status, TransactionStatus.ROLLED_BACK)
            self.assertIn("Current", settings.read_text(encoding="utf-8"))

    def test_cli_json_commands(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store_path = Path(tmp) / "store"
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = cli_main(["--store", str(store_path), "--json", "detect"])
            self.assertEqual(rc, 0)
            payload = json.loads(buf.getvalue())
            self.assertIn("desktop_family", payload)

            buf2 = io.StringIO()
            with redirect_stdout(buf2):
                rc2 = cli_main(["--store", str(store_path), "--json", "storage", "check"])
            self.assertEqual(rc2, 0)
            check = json.loads(buf2.getvalue())
            self.assertTrue(check["ok"])

            # Regression check: global flags (--json, --store) accepted after subcommands too
            buf3 = io.StringIO()
            with redirect_stdout(buf3):
                rc3 = cli_main(["detect", "--json", "--store", str(store_path)])
            self.assertEqual(rc3, 0)
            self.assertIn("desktop_family", json.loads(buf3.getvalue()))

            buf4 = io.StringIO()
            with redirect_stdout(buf4):
                rc4 = cli_main(["storage", "check", "--store", str(store_path), "--json"])
            self.assertEqual(rc4, 0)
            self.assertTrue(json.loads(buf4.getvalue())["ok"])


if __name__ == "__main__":
    unittest.main()
