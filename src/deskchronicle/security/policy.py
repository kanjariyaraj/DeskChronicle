"""Sensitive-path denylist and best-effort secret pattern scanner."""

from __future__ import annotations

import fnmatch
import re
from pathlib import PurePosixPath

from deskchronicle.domain.models import SecretWarning
from deskchronicle.security.paths import validate_relative_path

# Deny-by-default patterns matched against normalized paths relative to $HOME.
DEFAULT_DENY_PATTERNS: tuple[str, ...] = (
    ".ssh",
    ".ssh/*",
    ".gnupg",
    ".gnupg/*",
    ".pki",
    ".pki/*",
    ".password-store",
    ".password-store/*",
    ".local/share/keyrings",
    ".local/share/keyrings/*",
    ".local/share/kwalletd",
    ".local/share/kwalletd/*",
    ".local/share/fish/fish_history",
    ".bash_history",
    ".zsh_history",
    ".netrc",
    ".git-credentials",
    ".aws",
    ".aws/*",
    ".azure",
    ".azure/*",
    ".kube",
    ".kube/*",
    ".docker/config.json",
    ".config/gh/hosts.yml",
    ".config/rclone",
    ".config/rclone/*",
    ".config/google-chrome/*",
    ".config/chromium/*",
    ".config/BraveSoftware/*",
    ".config/vivaldi/*",
    ".config/microsoft-edge/*",
    ".mozilla/*",
    ".librewolf/*",
    ".env",
    "*.env",
    "*.pem",
    "*.key",
    "*.p12",
    "*.pfx",
    "*id_rsa*",
    "*id_ed25519*",
    "*id_ecdsa*",
    "*id_dsa*",
)

_SECRET_RULES: tuple[tuple[str, re.Pattern[bytes], str], ...] = (
    (
        "private_key_header",
        re.compile(rb"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----"),
        "Contains a private key header.",
    ),
    (
        "github_token",
        re.compile(rb"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{30,}\b"),
        "Contains a pattern matching a GitHub token.",
    ),
    (
        "aws_access_key",
        re.compile(rb"\bAKIA[0-9A-Z]{16}\b"),
        "Contains a pattern matching an AWS access key ID.",
    ),
    (
        "generic_api_secret",
        re.compile(
            rb"(?i)\b(?:api_key|secret_key|access_token|password)\s*[:=]\s*['\"]?[A-Za-z0-9/+_\-]{16,}"
        ),
        "Contains a key/value assignment resembling a credential or token.",
    ),
)


def is_sensitive_path(
    rel_path: str,
    extra_deny_patterns: tuple[str, ...] = (),
) -> bool:
    """Return True if the normalized relative path matches any deny rule."""
    normalized = validate_relative_path(rel_path)
    basename = PurePosixPath(normalized).name
    patterns = DEFAULT_DENY_PATTERNS + extra_deny_patterns
    for pattern in patterns:
        if fnmatch.fnmatch(normalized, pattern):
            return True
        if "/" not in pattern and fnmatch.fnmatch(basename, pattern):
            return True
    return False


def scan_bytes_for_secrets(item_key: str, data: bytes) -> list[SecretWarning]:
    """Best-effort secret scan returning warnings without exposing matched values."""
    warnings: list[SecretWarning] = []
    for rule_id, regex, description in _SECRET_RULES:
        if regex.search(data):
            warnings.append(
                SecretWarning(
                    item_key=item_key,
                    rule_id=rule_id,
                    description=description,
                )
            )
    return warnings
