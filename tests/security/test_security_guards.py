"""Security tests for path guards, symlink escapes, denylist, secrets, and runner."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

from deskchronicle.domain.models import PolicyError, ValidationError
from deskchronicle.security.paths import (
    ensure_regular_file_no_escape,
    resolve_safe_target,
    sanitize_file_mode,
    validate_relative_path,
)
from deskchronicle.security.policy import is_sensitive_path, scan_bytes_for_secrets
from deskchronicle.security.process import SubprocessRunner


class TestPathSecurity(unittest.TestCase):
    def test_rejects_traversal_absolute_backslash_null(self) -> None:
        for bad in ("../secret", "/etc/passwd", "a/../../b", "a\\b", "a\x00b", "", "."):
            with self.assertRaises((PolicyError, ValidationError)):
                validate_relative_path(bad)

    def test_rejects_symlink_escape_capture_and_restore(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            home = base / "home"
            outside = base / "outside"
            (home / ".config").mkdir(parents=True)
            outside.mkdir()
            secret = outside / "target.ini"
            secret.write_text("outside", encoding="utf-8")

            leaf_link = home / ".config" / "settings.ini"
            leaf_link.symlink_to(secret)
            with self.assertRaises(PolicyError):
                ensure_regular_file_no_escape(home, ".config/settings.ini")
            with self.assertRaises(PolicyError):
                resolve_safe_target(home, ".config/settings.ini")

            dir_link = home / ".config" / "linked_dir"
            dir_link.symlink_to(outside)
            with self.assertRaises(PolicyError):
                ensure_regular_file_no_escape(home, ".config/linked_dir/target.ini")
            with self.assertRaises(PolicyError):
                resolve_safe_target(home, ".config/linked_dir/target.ini")

    def test_rejects_fifo_special_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            cfg = home / ".config"
            cfg.mkdir()
            fifo = cfg / "pipe"
            os.mkfifo(fifo)
            with self.assertRaises(PolicyError):
                ensure_regular_file_no_escape(home, ".config/pipe")

    def test_sanitize_file_mode_strips_special_bits(self) -> None:
        self.assertEqual(sanitize_file_mode(0o4755), 0o0755)
        self.assertEqual(sanitize_file_mode(0o2644), 0o0644)
        self.assertEqual(sanitize_file_mode(0o1777), 0o0777)


class TestPolicyAndSecrets(unittest.TestCase):
    def test_sensitive_paths_denied_by_default(self) -> None:
        for path in (
            ".ssh/id_ed25519",
            ".gnupg/secring.gpg",
            ".local/share/keyrings/login.keyring",
            ".config/google-chrome/Default/Cookies",
            ".bash_history",
            ".config/gh/hosts.yml",
            ".config/app/.env",
            ".config/app/server.key",
        ):
            self.assertTrue(is_sensitive_path(path), f"Expected denied: {path}")

        self.assertFalse(is_sensitive_path(".config/gtk-3.0/settings.ini"))
        self.assertFalse(is_sensitive_path(".config/user-dirs.dirs"))

    def test_secret_scanner_detects_without_exposing_value(self) -> None:
        fake_key = "AKIA" + "0123456789ABCDEF"
        data = f"aws_access_key_id = {fake_key}\n".encode()
        warnings = scan_bytes_for_secrets(".config/test.ini", data)
        self.assertEqual(len(warnings), 1)
        self.assertEqual(warnings[0].rule_id, "aws_access_key")
        self.assertNotIn(fake_key, warnings[0].description)


class TestSubprocessRunner(unittest.TestCase):
    def test_rejects_null_byte_args(self) -> None:
        runner = SubprocessRunner()
        with self.assertRaises(ValueError):
            runner.run(["echo", "bad\x00arg"])

    def test_missing_binary_returns_127(self) -> None:
        runner = SubprocessRunner()
        res = runner.run(["deskchronicle-nonexistent-binary-xyz"])
        self.assertEqual(res.returncode, 127)


if __name__ == "__main__":
    unittest.main()
