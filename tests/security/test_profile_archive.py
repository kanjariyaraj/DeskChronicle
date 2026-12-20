"""Security and round-trip tests for portable `.dstate` profile archives."""

from __future__ import annotations

import io
import json
import tarfile
import tempfile
import unittest
from pathlib import Path

from deskchronicle.adapters.xdg import GenericXdgAdapter
from deskchronicle.application.service import DeskChronicleService
from deskchronicle.domain.models import EnvironmentInfo, IntegrityError, PolicyError, ValidationError
from deskchronicle.profiles.archive import export_profile, import_profile, inspect_profile
from deskchronicle.storage.store import LocalStore, sha256_bytes


def _env() -> EnvironmentInfo:
    return EnvironmentInfo("cachyos", "CachyOS", "rolling", "x86_64", "GNOME", "gnome", "51.2", "wayland", True, {})


def _write_custom_tar(path: Path, entries: list[tuple[str, bytes, int | None]]) -> None:
    with tarfile.open(path, "w:gz") as tar:
        for name, data, sym_flag in entries:
            info = tarfile.TarInfo(name=name)
            if sym_flag is not None:
                info.type = tarfile.SYMTYPE
                info.linkname = "/etc/passwd"
                tar.addfile(info)
            else:
                info.size = len(data)
                tar.addfile(info, io.BytesIO(data))


class TestProfileArchive(unittest.TestCase):
    def test_export_inspect_and_import_round_trip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            home = base / "home"
            gtk = home / ".config" / "gtk-3.0"
            gtk.mkdir(parents=True)
            (gtk / "settings.ini").write_text("[Settings]\ngtk-theme-name=Adwaita\n", encoding="utf-8")

            src_store = LocalStore(base / "src_store")
            svc = DeskChronicleService(
                store=src_store,
                home_dir=home,
                adapters=[GenericXdgAdapter(home_dir=home)],
                env_override=_env(),
            )
            snap = svc.create_snapshot(name="export-me")
            archive = base / "my-setup.dstate"
            exported = export_profile(
                src_store, snap.snapshot_id, archive, license_id="MIT", provenance_note="test"
            )
            self.assertTrue(archive.is_file())
            self.assertEqual(exported["objects_exported"], 1)

            info = inspect_profile(archive, target_env=_env())
            self.assertTrue(info["valid"])
            self.assertEqual(info["snapshot_id"], snap.snapshot_id)

            dst_store = LocalStore(base / "dst_store")
            imp = import_profile(dst_store, archive, target_env=_env())
            self.assertTrue(imp["imported"])
            self.assertTrue(dst_store.verify_integrity()["ok"])

    def test_rejects_symlink_traversal_script_duplicate_and_tampering(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            manifest = json.dumps(
                {
                    "format": "deskchronicle-dstate",
                    "format_version": 1,
                    "min_reader_version": 1,
                    "object_hashes": [],
                    "snapshot": {"schema_version": 1, "snapshot_id": "snap-1", "name": "x"},
                }
            ).encode("utf-8")

            sym_tar = base / "sym.dstate"
            _write_custom_tar(sym_tar, [("manifest.json", manifest, None), ("objects/link", b"", 1)])
            with self.assertRaises(PolicyError):
                inspect_profile(sym_tar)

            trav_tar = base / "trav.dstate"
            _write_custom_tar(trav_tar, [("manifest.json", manifest, None), ("../evil", b"x", None)])
            with self.assertRaises(PolicyError):
                inspect_profile(trav_tar)

            script_tar = base / "script.dstate"
            _write_custom_tar(script_tar, [("manifest.json", manifest, None), ("install.sh", b"#!/bin/sh\n", None)])
            with self.assertRaises(PolicyError):
                inspect_profile(script_tar)

            dup_tar = base / "dup.dstate"
            _write_custom_tar(dup_tar, [("manifest.json", manifest, None), ("manifest.json", manifest, None)])
            with self.assertRaises(PolicyError):
                inspect_profile(dup_tar)

            fake_digest = sha256_bytes(b"real")
            tampered_tar = base / "tampered.dstate"
            _write_custom_tar(
                tampered_tar,
                [("manifest.json", manifest, None), (f"objects/{fake_digest}", b"TAMPERED", None)],
            )
            with self.assertRaises(IntegrityError):
                inspect_profile(tampered_tar)

            empty_tar = base / "empty.dstate"
            empty_tar.write_bytes(b"")
            with self.assertRaises(ValidationError):
                inspect_profile(empty_tar)


if __name__ == "__main__":
    unittest.main()
