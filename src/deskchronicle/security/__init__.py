"""Security guards: paths, policy, secret scanning, and safe subprocess execution."""

from deskchronicle.security.paths import (
    ensure_regular_file_no_escape,
    resolve_safe_target,
    sanitize_file_mode,
    validate_relative_path,
)
from deskchronicle.security.policy import (
    DEFAULT_DENY_PATTERNS,
    is_sensitive_path,
    scan_bytes_for_secrets,
)
from deskchronicle.security.process import CommandResult, SafeRunner, SubprocessRunner

__all__ = [
    "CommandResult",
    "DEFAULT_DENY_PATTERNS",
    "SafeRunner",
    "SubprocessRunner",
    "ensure_regular_file_no_escape",
    "is_sensitive_path",
    "resolve_safe_target",
    "sanitize_file_mode",
    "scan_bytes_for_secrets",
    "validate_relative_path",
]
