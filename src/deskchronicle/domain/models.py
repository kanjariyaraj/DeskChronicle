"""Typed domain entities, enums, and exception hierarchy."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any


class DeskChronicleError(Exception):
    """Base exception for DeskChronicle."""


class ValidationError(DeskChronicleError):
    """Raised when input data, paths, or manifests fail validation."""


class PolicyError(DeskChronicleError):
    """Raised when an operation violates security or privacy policy."""


class StorageError(DeskChronicleError):
    """Raised when local storage operations fail."""


class IntegrityError(StorageError):
    """Raised when a content hash or manifest integrity check fails."""


class RestoreError(DeskChronicleError):
    """Raised when a restore operation cannot proceed safely."""


class CapabilityStatus(StrEnum):
    SUPPORTED = "supported"
    EXPERIMENTAL = "experimental"
    PARTIAL = "partial"
    READ_ONLY = "read-only"
    UNSUPPORTED = "unsupported"
    UNKNOWN = "unknown"


class RiskLevel(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    BLOCKED = "blocked"


class RestoreActionKind(StrEnum):
    WRITE_FILE = "write_file"
    LOAD_DCONF = "load_dconf"
    SKIP = "skip"


class TransactionStatus(StrEnum):
    PLANNED = "planned"
    CHECKPOINTING = "checkpointing"
    STAGING = "staging"
    APPLYING = "applying"
    VERIFYING = "verifying"
    VERIFIED = "verified"
    FAILED = "failed"
    ROLLING_BACK = "rolling_back"
    ROLLED_BACK = "rolled_back"
    ROLLBACK_FAILED = "rollback_failed"


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format with microsecond precision."""
    return datetime.now(tz=UTC).isoformat(timespec="microseconds")


@dataclass(frozen=True)
class EnvironmentInfo:
    """Privacy-minimized description of the detected Linux desktop environment."""

    os_id: str
    os_name: str
    os_version: str
    architecture: str
    desktop_raw: str
    desktop_family: str
    desktop_version: str
    session_type: str
    dbus_session_available: bool
    available_tools: dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> EnvironmentInfo:
        return cls(
            os_id=str(data.get("os_id", "unknown")),
            os_name=str(data.get("os_name", "Unknown")),
            os_version=str(data.get("os_version", "unknown")),
            architecture=str(data.get("architecture", "unknown")),
            desktop_raw=str(data.get("desktop_raw", "unknown")),
            desktop_family=str(data.get("desktop_family", "unknown")),
            desktop_version=str(data.get("desktop_version", "unknown")),
            session_type=str(data.get("session_type", "unknown")),
            dbus_session_available=bool(data.get("dbus_session_available", False)),
            available_tools={
                str(k): str(v) for k, v in dict(data.get("available_tools", {})).items()
            },
        )


@dataclass(frozen=True)
class AdapterCapabilityReport:
    """Explicit per-action capability reporting for an adapter."""

    adapter_id: str
    display_name: str
    detected: bool
    detection: CapabilityStatus
    inventory: CapabilityStatus
    capture: CapabilityStatus
    diff: CapabilityStatus
    restore_plan: CapabilityStatus
    restore_apply: CapabilityStatus
    verify: CapabilityStatus
    rollback: CapabilityStatus
    requires_dbus_session: bool
    requires_restart_or_logout: str
    required_binaries: tuple[str, ...]
    missing_binaries: tuple[str, ...]
    known_limitations: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        raw = asdict(self)
        for key in (
            "detection",
            "inventory",
            "capture",
            "diff",
            "restore_plan",
            "restore_apply",
            "verify",
            "rollback",
        ):
            raw[key] = str(raw[key])
        raw["required_binaries"] = list(self.required_binaries)
        raw["missing_binaries"] = list(self.missing_binaries)
        raw["known_limitations"] = list(self.known_limitations)
        return raw


@dataclass(frozen=True)
class SecretWarning:
    """Best-effort secret finding without ever exposing the secret value."""

    item_key: str
    rule_id: str
    description: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> SecretWarning:
        return cls(
            item_key=str(data["item_key"]),
            rule_id=str(data["rule_id"]),
            description=str(data["description"]),
        )


@dataclass(frozen=True)
class CapturedItem:
    """A single captured configuration file or structured settings dump."""

    key: str  # Logical identifier, e.g. relative home path ".config/user-dirs.dirs" or "dconf:/"
    kind: str  # "file" or "dconf_dump"
    sha256: str
    size_bytes: int
    mode: int = 0o600
    is_text: bool = True
    portable: bool = True

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> CapturedItem:
        return cls(
            key=str(data["key"]),
            kind=str(data["kind"]),
            sha256=str(data["sha256"]),
            size_bytes=int(data["size_bytes"]),
            mode=int(data.get("mode", 0o600)) & 0o0777,
            is_text=bool(data.get("is_text", True)),
            portable=bool(data.get("portable", True)),
        )


@dataclass(frozen=True)
class SnapshotComponent:
    """A logical component captured by a single adapter."""

    component_id: str
    adapter_id: str
    category: str
    description: str
    items: tuple[CapturedItem, ...] = ()
    skipped: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "component_id": self.component_id,
            "adapter_id": self.adapter_id,
            "category": self.category,
            "description": self.description,
            "items": [item.to_dict() for item in self.items],
            "skipped": list(self.skipped),
            "warnings": list(self.warnings),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> SnapshotComponent:
        return cls(
            component_id=str(data["component_id"]),
            adapter_id=str(data["adapter_id"]),
            category=str(data["category"]),
            description=str(data.get("description", "")),
            items=tuple(CapturedItem.from_dict(i) for i in data.get("items", [])),
            skipped=tuple(str(s) for s in data.get("skipped", [])),
            warnings=tuple(str(w) for w in data.get("warnings", [])),
        )


@dataclass(frozen=True)
class Snapshot:
    """Immutable snapshot manifest stored as versioned JSON."""

    schema_version: int
    snapshot_id: str
    name: str
    note: str
    kind: str  # "manual" | "pre_restore_checkpoint"
    created_at: str
    environment: EnvironmentInfo
    components: tuple[SnapshotComponent, ...] = ()
    secret_warnings: tuple[SecretWarning, ...] = ()
    tags: tuple[str, ...] = ()

    def total_items(self) -> int:
        return sum(len(c.items) for c in self.components)

    def total_bytes(self) -> int:
        return sum(i.size_bytes for c in self.components for i in c.items)

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "snapshot_id": self.snapshot_id,
            "name": self.name,
            "note": self.note,
            "kind": self.kind,
            "created_at": self.created_at,
            "environment": self.environment.to_dict(),
            "components": [c.to_dict() for c in self.components],
            "secret_warnings": [w.to_dict() for w in self.secret_warnings],
            "tags": list(self.tags),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Snapshot:
        if "schema_version" not in data or "snapshot_id" not in data:
            raise ValidationError("Invalid snapshot manifest: missing required fields.")
        return cls(
            schema_version=int(data["schema_version"]),
            snapshot_id=str(data["snapshot_id"]),
            name=str(data.get("name", "")),
            note=str(data.get("note", "")),
            kind=str(data.get("kind", "manual")),
            created_at=str(data.get("created_at", "")),
            environment=EnvironmentInfo.from_dict(dict(data.get("environment", {}))),
            components=tuple(
                SnapshotComponent.from_dict(c) for c in data.get("components", [])
            ),
            secret_warnings=tuple(
                SecretWarning.from_dict(w) for w in data.get("secret_warnings", [])
            ),
            tags=tuple(str(t) for t in data.get("tags", [])),
        )


@dataclass(frozen=True)
class ItemDiff:
    key: str
    change: str  # "added" | "removed" | "modified"
    old_sha256: str | None
    new_sha256: str | None
    old_size: int | None
    new_size: int | None
    unified_diff: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ComponentDiff:
    component_id: str
    change: str  # "added" | "removed" | "modified" | "unchanged"
    item_diffs: tuple[ItemDiff, ...] = ()
    unchanged_count: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "component_id": self.component_id,
            "change": self.change,
            "item_diffs": [d.to_dict() for d in self.item_diffs],
            "unchanged_count": self.unchanged_count,
        }


@dataclass(frozen=True)
class SnapshotDiff:
    old_snapshot_id: str
    new_snapshot_id: str
    components: tuple[ComponentDiff, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "old_snapshot_id": self.old_snapshot_id,
            "new_snapshot_id": self.new_snapshot_id,
            "components": [c.to_dict() for c in self.components],
        }


@dataclass(frozen=True)
class RestoreAction:
    action_id: str
    component_id: str
    adapter_id: str
    kind: RestoreActionKind
    target: str  # Relative home path for files, or dconf path for dconf
    sha256: str | None
    mode: int
    risk: RiskLevel
    reason: str
    size_bytes: int = 0

    def to_dict(self) -> dict[str, Any]:
        raw = asdict(self)
        raw["kind"] = str(self.kind)
        raw["risk"] = str(self.risk)
        return raw

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> RestoreAction:
        return cls(
            action_id=str(data["action_id"]),
            component_id=str(data["component_id"]),
            adapter_id=str(data["adapter_id"]),
            kind=RestoreActionKind(data["kind"]),
            target=str(data["target"]),
            sha256=str(data["sha256"]) if data.get("sha256") is not None else None,
            mode=int(data.get("mode", 0o600)) & 0o0777,
            risk=RiskLevel(data["risk"]),
            reason=str(data.get("reason", "")),
            size_bytes=int(data.get("size_bytes", 0)),
        )


@dataclass(frozen=True)
class RestorePlan:
    schema_version: int
    plan_id: str
    source_snapshot_id: str
    created_at: str
    target_environment: EnvironmentInfo
    selected_components: tuple[str, ...]
    actions: tuple[RestoreAction, ...]
    warnings: tuple[str, ...]
    blocked: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "plan_id": self.plan_id,
            "source_snapshot_id": self.source_snapshot_id,
            "created_at": self.created_at,
            "target_environment": self.target_environment.to_dict(),
            "selected_components": list(self.selected_components),
            "actions": [a.to_dict() for a in self.actions],
            "warnings": list(self.warnings),
            "blocked": self.blocked,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> RestorePlan:
        return cls(
            schema_version=int(data["schema_version"]),
            plan_id=str(data["plan_id"]),
            source_snapshot_id=str(data["source_snapshot_id"]),
            created_at=str(data["created_at"]),
            target_environment=EnvironmentInfo.from_dict(
                dict(data.get("target_environment", {}))
            ),
            selected_components=tuple(str(c) for c in data.get("selected_components", [])),
            actions=tuple(RestoreAction.from_dict(a) for a in data.get("actions", [])),
            warnings=tuple(str(w) for w in data.get("warnings", [])),
            blocked=bool(data.get("blocked", False)),
        )


@dataclass(frozen=True)
class RestoreOperationRecord:
    action_id: str
    component_id: str
    adapter_id: str
    target: str
    status: str  # "applied" | "verified" | "skipped" | "failed" | "rolled_back"
    message: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> RestoreOperationRecord:
        return cls(
            action_id=str(data["action_id"]),
            component_id=str(data["component_id"]),
            adapter_id=str(data["adapter_id"]),
            target=str(data["target"]),
            status=str(data["status"]),
            message=str(data.get("message", "")),
        )


@dataclass(frozen=True)
class RestoreTransaction:
    schema_version: int
    transaction_id: str
    plan_id: str
    source_snapshot_id: str
    checkpoint_snapshot_id: str | None
    status: TransactionStatus
    started_at: str
    finished_at: str | None
    operations: tuple[RestoreOperationRecord, ...]
    notes: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "transaction_id": self.transaction_id,
            "plan_id": self.plan_id,
            "source_snapshot_id": self.source_snapshot_id,
            "checkpoint_snapshot_id": self.checkpoint_snapshot_id,
            "status": str(self.status),
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "operations": [o.to_dict() for o in self.operations],
            "notes": list(self.notes),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> RestoreTransaction:
        return cls(
            schema_version=int(data["schema_version"]),
            transaction_id=str(data["transaction_id"]),
            plan_id=str(data["plan_id"]),
            source_snapshot_id=str(data["source_snapshot_id"]),
            checkpoint_snapshot_id=(
                str(data["checkpoint_snapshot_id"])
                if data.get("checkpoint_snapshot_id") is not None
                else None
            ),
            status=TransactionStatus(data["status"]),
            started_at=str(data["started_at"]),
            finished_at=str(data["finished_at"]) if data.get("finished_at") else None,
            operations=tuple(
                RestoreOperationRecord.from_dict(o) for o in data.get("operations", [])
            ),
            notes=tuple(str(n) for n in data.get("notes", [])),
        )
