"""Adapter tests using temporary HOME directories and a fake dconf runner."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from deskchronicle.adapters.gnome import GnomeAdapter
from deskchronicle.adapters.xdg import GenericXdgAdapter
from deskchronicle.domain.models import CapabilityStatus, EnvironmentInfo, RestoreActionKind, RiskLevel
from deskchronicle.security.process import CommandResult
from deskchronicle.storage.store import LocalStore


class FakeDconfRunner:
    def __init__(self, state: dict[str, str] | None = None, fail_load: bool = False) -> None:
        self.state: dict[str, str] = dict(state or {})
        self.fail_load = fail_load
        self.calls: list[list[str]] = []

    def run(
        self,
        args: list[str],
        *,
        stdin_text: str | None = None,
        timeout_seconds: float = 15.0,
        env_overrides: dict[str, str] | None = None,
    ) -> CommandResult:
        self.calls.append(args)
        if len(args) >= 3 and args[1] == "dump":
            return CommandResult(0, self.state.get(args[2], ""), "")
        if len(args) >= 3 and args[1] == "load":
            if self.fail_load:
                return CommandResult(1, "", "simulated dconf load error")
            self.state[args[2]] = stdin_text or ""
            return CommandResult(0, "", "")
        return CommandResult(1, "", f"unsupported fake call: {args}")


def _gnome_env(*, dbus: bool = True, has_dconf: bool = True) -> EnvironmentInfo:
    tools = {"dconf": "/usr/bin/dconf"} if has_dconf else {}
    return EnvironmentInfo(
        os_id="cachyos",
        os_name="CachyOS",
        os_version="rolling",
        architecture="x86_64",
        desktop_raw="GNOME",
        desktop_family="gnome",
        desktop_version="GNOME Shell 51.2",
        session_type="wayland",
        dbus_session_available=dbus,
        available_tools=tools,
    )


class TestGenericXdgAdapter(unittest.TestCase):
    def test_capture_plan_apply_verify_and_skip_unchanged(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            home = base / "home"
            store = LocalStore(base / "store")
            gtk_dir = home / ".config" / "gtk-3.0"
            gtk_dir.mkdir(parents=True)
            settings = gtk_dir / "settings.ini"
            settings.write_text("[Settings]\ngtk-application-prefer-dark-theme=1\n", encoding="utf-8")

            adapter = GenericXdgAdapter(home_dir=home)
            env = _gnome_env()
            comps, secret_warnings = adapter.capture(env, store)
            self.assertEqual(secret_warnings, [])
            appearance = next(c for c in comps if c.component_id == "xdg:desktop-appearance")
            self.assertEqual(len(appearance.items), 1)

            # Unchanged -> skipped
            actions, _ = adapter.plan_restore(appearance, env, store)
            self.assertEqual(actions[0].kind, RestoreActionKind.SKIP)

            # Modify file -> write planned -> apply -> verify
            settings.write_text("[Settings]\ngtk-application-prefer-dark-theme=0\n", encoding="utf-8")
            actions, _ = adapter.plan_restore(appearance, env, store)
            self.assertEqual(actions[0].kind, RestoreActionKind.WRITE_FILE)
            ok, _ = adapter.apply_action(actions[0], env, store)
            self.assertTrue(ok)
            v_ok, _ = adapter.verify_action(actions[0], env, store)
            self.assertTrue(v_ok)
            self.assertIn("=1", settings.read_text(encoding="utf-8"))


class TestGnomeAdapter(unittest.TestCase):
    def test_capture_and_restore_with_fake_runner(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = LocalStore(Path(tmp) / "store")
            runner = FakeDconfRunner(
                {"/org/gnome/desktop/interface/": "[/]\ncolor-scheme='prefer-dark'\n"}
            )
            adapter = GnomeAdapter(runner=runner)
            env = _gnome_env()
            comps, _ = adapter.capture(env, store)
            iface = next(c for c in comps if c.component_id == "gnome:interface")
            self.assertEqual(len(iface.items), 1)

            runner.state["/org/gnome/desktop/interface/"] = "[/]\ncolor-scheme='default'\n"
            actions, warnings = adapter.plan_restore(iface, env, store)
            self.assertEqual(actions[0].kind, RestoreActionKind.LOAD_DCONF)
            self.assertTrue(any("additive" in w for w in warnings))

            ok, _ = adapter.apply_action(actions[0], env, store)
            self.assertTrue(ok)
            v_ok, _ = adapter.verify_action(actions[0], env, store)
            self.assertTrue(v_ok)
            self.assertIn("prefer-dark", runner.state["/org/gnome/desktop/interface/"])

    def test_blocks_when_dbus_missing_or_cross_de(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = LocalStore(Path(tmp) / "store")
            runner = FakeDconfRunner({"/org/gnome/desktop/interface/": "[/]\nfont-name='Sans 11'\n"})
            adapter = GnomeAdapter(runner=runner)
            comps, _ = adapter.capture(_gnome_env(dbus=True), store)
            iface = next(c for c in comps if c.component_id == "gnome:interface")

            no_dbus_env = _gnome_env(dbus=False)
            self.assertEqual(adapter.capabilities(no_dbus_env).restore_apply, CapabilityStatus.UNSUPPORTED)
            actions, _ = adapter.plan_restore(iface, no_dbus_env, store)
            self.assertEqual(actions[0].risk, RiskLevel.BLOCKED)

            kde_env = EnvironmentInfo(
                os_id="cachyos",
                os_name="CachyOS",
                os_version="rolling",
                architecture="x86_64",
                desktop_raw="KDE",
                desktop_family="kde",
                desktop_version="unknown",
                session_type="wayland",
                dbus_session_available=True,
                available_tools={"dconf": "/usr/bin/dconf"},
            )
            actions_kde, _ = adapter.plan_restore(iface, kde_env, store)
            self.assertEqual(actions_kde[0].risk, RiskLevel.BLOCKED)


if __name__ == "__main__":
    unittest.main()
