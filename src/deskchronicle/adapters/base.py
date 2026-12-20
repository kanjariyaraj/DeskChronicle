"""Adapter contract for desktop environments and configuration families."""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path

from deskchronicle.domain.models import (
    AdapterCapabilityReport,
    EnvironmentInfo,
    RestoreAction,
    SecretWarning,
    SnapshotComponent,
)
from deskchronicle.security.process import SafeRunner
from deskchronicle.storage.store import LocalStore


class DesktopAdapter(ABC):
    """Stable interface every desktop environment adapter implements."""

    adapter_id: str
    display_name: str
    required_binaries: tuple[str, ...] = ()
    requires_dbus_session: bool = False
    requires_restart_or_logout: str = "Usually no restart required."
    known_limitations: tuple[str, ...] = ()

    def __init__(self, *, home_dir: Path | None = None, runner: SafeRunner | None = None) -> None:
        self.home_dir = home_dir if home_dir is not None else Path.home()
        self.runner = runner

    @abstractmethod
    def detect(self, env: EnvironmentInfo) -> bool:
        """Return True if this adapter is relevant for the detected environment."""

    @abstractmethod
    def capabilities(self, env: EnvironmentInfo) -> AdapterCapabilityReport:
        """Report honest per-action capabilities for the detected environment."""

    @abstractmethod
    def capture(
        self,
        env: EnvironmentInfo,
        store: LocalStore,
        extra_deny_patterns: tuple[str, ...] = (),
        selected_components: set[str] | None = None,
    ) -> tuple[list[SnapshotComponent], list[SecretWarning]]:
        """Read-only capture into `store`."""

    @abstractmethod
    def plan_restore(
        self,
        component: SnapshotComponent,
        env: EnvironmentInfo,
        store: LocalStore,
        extra_deny_patterns: tuple[str, ...] = (),
    ) -> tuple[list[RestoreAction], list[str]]:
        """Build dry-run restore actions and warnings without modifying live state."""

    @abstractmethod
    def apply_action(
        self,
        action: RestoreAction,
        env: EnvironmentInfo,
        store: LocalStore,
    ) -> tuple[bool, str]:
        """Execute a single validated restore action."""

    @abstractmethod
    def verify_action(
        self,
        action: RestoreAction,
        env: EnvironmentInfo,
        store: LocalStore,
    ) -> tuple[bool, str]:
        """Verify that a single applied action matches expected state."""
