"""Unit tests for content-addressed storage and environment detection."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from deskchronicle.domain.models import IntegrityError, ValidationError
from deskchronicle.platform.detect import detect_environment
from deskchronicle.storage.store import LocalStore, sha256_bytes


class TestLocalStore(unittest.TestCase):
    def test_put_get_and_deduplicate_objects(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = LocalStore(Path(tmp) / "store")
            payload = b"hello desktop state\n"
            d1, s1 = store.put_object(payload)
            d2, s2 = store.put_object(payload)

            self.assertEqual(d1, d2)
            self.assertEqual(d1, sha256_bytes(payload))
            self.assertEqual(s1, len(payload))
            self.assertEqual(s2, len(payload))
            self.assertEqual(store.get_object(d1), payload)

            objs = [p for p in store.objects_dir.rglob("*") if p.is_file()]
            self.assertEqual(len(objs), 1)

    def test_corrupted_object_raises_integrity_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = LocalStore(Path(tmp) / "store")
            digest, _ = store.put_object(b"original content")
            obj_path = store.objects_dir / digest[:2] / digest
            obj_path.write_bytes(b"tampered content")

            with self.assertRaises(IntegrityError):
                store.get_object(digest, verify=True)

    def test_invalid_digest_and_snapshot_id_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = LocalStore(Path(tmp) / "store")
            with self.assertRaises(ValidationError):
                store.get_object("../etc/passwd")
            with self.assertRaises(ValidationError):
                store.load_snapshot("../../evil")


class TestDetectEnvironment(unittest.TestCase):
    def test_detect_parses_os_release_and_session(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            os_release = Path(tmp) / "os-release"
            os_release.write_text(
                'ID=fedora\nPRETTY_NAME="Fedora Linux 42"\nVERSION_ID="42"\n',
                encoding="utf-8",
            )
            env_info = detect_environment(
                env={
                    "XDG_CURRENT_DESKTOP": "GNOME",
                    "XDG_SESSION_TYPE": "wayland",
                    "DBUS_SESSION_BUS_ADDRESS": "unix:path=/run/user/1000/bus",
                },
                os_release_path=os_release,
                probe_tools=False,
            )
            self.assertEqual(env_info.os_id, "fedora")
            self.assertEqual(env_info.os_name, "Fedora Linux 42")
            self.assertEqual(env_info.os_version, "42")
            self.assertEqual(env_info.desktop_family, "gnome")
            self.assertEqual(env_info.session_type, "wayland")
            self.assertTrue(env_info.dbus_session_available)

    def test_detect_normalizes_kde_and_no_dbus(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "does-not-exist"
            env_info = detect_environment(
                env={"XDG_CURRENT_DESKTOP": "KDE:Plasma", "DISPLAY": ":0"},
                os_release_path=missing,
                probe_tools=False,
            )
            self.assertEqual(env_info.desktop_family, "kde")
            self.assertEqual(env_info.session_type, "x11")
            self.assertFalse(env_info.dbus_session_available)


if __name__ == "__main__":
    unittest.main()
