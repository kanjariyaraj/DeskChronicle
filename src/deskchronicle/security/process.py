"""Shell-free subprocess execution with timeouts and output limits."""

from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class CommandResult:
    returncode: int
    stdout: str
    stderr: str


class SafeRunner(Protocol):
    """Protocol allowing adapters to be tested with fake runners."""

    def run(
        self,
        args: list[str],
        *,
        stdin_text: str | None = None,
        timeout_seconds: float = 15.0,
        env_overrides: dict[str, str] | None = None,
    ) -> CommandResult: ...


class SubprocessRunner:
    """Safe default subprocess runner enforcing shell=False, timeouts, and output caps."""

    def __init__(self, max_output_bytes: int = 16 * 1024 * 1024) -> None:
        self._max_output_bytes = max_output_bytes

    def run(
        self,
        args: list[str],
        *,
        stdin_text: str | None = None,
        timeout_seconds: float = 15.0,
        env_overrides: dict[str, str] | None = None,
    ) -> CommandResult:
        if not args or not isinstance(args, list):
            raise ValueError("Command arguments must be a non-empty list.")
        for item in args:
            if not isinstance(item, str) or "\x00" in item:
                raise ValueError("Command arguments must be strings without null bytes.")

        # Preserve minimal safe environment needed for D-Bus and localization
        env: dict[str, str] = {}
        for key in (
            "PATH",
            "HOME",
            "USER",
            "LOGNAME",
            "LANG",
            "LC_ALL",
            "XDG_RUNTIME_DIR",
            "XDG_CONFIG_HOME",
            "XDG_DATA_HOME",
            "XDG_CURRENT_DESKTOP",
            "XDG_SESSION_TYPE",
            "DBUS_SESSION_BUS_ADDRESS",
        ):
            val = os.environ.get(key)
            if val is not None:
                env[key] = val
        if env_overrides:
            env.update(env_overrides)

        try:
            proc = subprocess.run(  # noqa: S603
                args,
                input=stdin_text.encode("utf-8") if stdin_text is not None else None,
                capture_output=True,
                shell=False,
                timeout=timeout_seconds,
                env=env,
                check=False,
            )
        except FileNotFoundError as exc:
            return CommandResult(returncode=127, stdout="", stderr=str(exc))
        except subprocess.TimeoutExpired:
            return CommandResult(
                returncode=124,
                stdout="",
                stderr=f"Command timed out after {timeout_seconds}s.",
            )

        stdout_bytes = proc.stdout[: self._max_output_bytes]
        stderr_bytes = proc.stderr[: self._max_output_bytes]
        return CommandResult(
            returncode=proc.returncode,
            stdout=stdout_bytes.decode("utf-8", errors="replace"),
            stderr=stderr_bytes.decode("utf-8", errors="replace"),
        )
