"""Content-addressed SHA-256 object store and atomic JSON metadata storage."""

from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
from pathlib import Path
from typing import Any

from deskchronicle.domain.models import (
    IntegrityError,
    RestorePlan,
    RestoreTransaction,
    Snapshot,
    StorageError,
    ValidationError,
)

_SAFE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def default_store_root() -> Path:
    xdg_data = os.environ.get("XDG_DATA_HOME")
    base = Path(xdg_data) if xdg_data else Path.home() / ".local" / "share"
    return base / "deskchronicle"


def _validate_id(value: str, label: str) -> str:
    if not _SAFE_ID_RE.match(value):
        raise ValidationError(f"Invalid {label}: {value!r}")
    return value


def _validate_digest(digest: str) -> str:
    if not _SHA256_RE.match(digest):
        raise ValidationError(f"Invalid SHA-256 digest: {digest!r}")
    return digest


def atomic_write_bytes(target: Path, data: bytes, mode: int = 0o600) -> None:
    """Atomically write bytes to `target` using a same-directory temp file and fsync."""
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".dc-tmp-", dir=str(target.parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(tmp_path, mode & 0o0777)
        os.replace(tmp_path, target)
    except Exception as exc:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise StorageError(f"Atomic write failed for {target}: {exc}") from exc


def atomic_write_json(target: Path, payload: dict[str, Any]) -> None:
    encoded = (json.dumps(payload, indent=2, sort_keys=True) + "\n").encode("utf-8")
    atomic_write_bytes(target, encoded, mode=0o600)


class LocalStore:
    """Local filesystem store with CAS objects, versioned manifests, plans, and journals."""

    def __init__(self, root: Path | None = None) -> None:
        self.root = (root if root is not None else default_store_root()).resolve(strict=False)
        self.objects_dir = self.root / "objects"
        self.snapshots_dir = self.root / "snapshots"
        self.plans_dir = self.root / "plans"
        self.transactions_dir = self.root / "transactions"

    def ensure_initialized(self) -> None:
        for path in (
            self.root,
            self.objects_dir,
            self.snapshots_dir,
            self.plans_dir,
            self.transactions_dir,
        ):
            path.mkdir(parents=True, exist_ok=True)

    def _object_path(self, digest: str) -> Path:
        clean = _validate_digest(digest)
        return self.objects_dir / clean[:2] / clean

    def put_object(self, data: bytes) -> tuple[str, int]:
        """Store payload bytes by SHA-256 hash; deduplicate if already present."""
        self.ensure_initialized()
        digest = sha256_bytes(data)
        obj_path = self._object_path(digest)
        if not obj_path.exists():
            atomic_write_bytes(obj_path, data, mode=0o600)
        return digest, len(data)

    def get_object(self, digest: str, *, verify: bool = True) -> bytes:
        obj_path = self._object_path(digest)
        if not obj_path.is_file():
            raise IntegrityError(f"Missing content object: {digest}")
        data = obj_path.read_bytes()
        if verify:
            actual = sha256_bytes(data)
            if actual != digest:
                raise IntegrityError(
                    f"Object integrity check failed for {digest}: got {actual}"
                )
        return data

    def has_object(self, digest: str) -> bool:
        return self._object_path(digest).is_file()

    def save_snapshot(self, snapshot: Snapshot) -> Path:
        self.ensure_initialized()
        sid = _validate_id(snapshot.snapshot_id, "snapshot_id")
        manifest_path = self.snapshots_dir / sid / "manifest.json"
        atomic_write_json(manifest_path, snapshot.to_dict())
        return manifest_path

    def load_snapshot(self, snapshot_id: str) -> Snapshot:
        sid = _validate_id(snapshot_id, "snapshot_id")
        manifest_path = self.snapshots_dir / sid / "manifest.json"
        if not manifest_path.is_file():
            raise StorageError(f"Snapshot not found: {snapshot_id}")
        try:
            raw = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise IntegrityError(f"Corrupted snapshot manifest {snapshot_id}: {exc}") from exc
        if not isinstance(raw, dict):
            raise IntegrityError(f"Snapshot manifest is not an object: {snapshot_id}")
        return Snapshot.from_dict(raw)

    def list_snapshots(self) -> list[Snapshot]:
        if not self.snapshots_dir.is_dir():
            return []
        snapshots: list[Snapshot] = []
        for entry in sorted(self.snapshots_dir.iterdir()):
            if entry.is_dir() and (entry / "manifest.json").is_file():
                snapshots.append(self.load_snapshot(entry.name))
        snapshots.sort(key=lambda s: (s.created_at, s.snapshot_id), reverse=True)
        return snapshots

    def save_plan(self, plan: RestorePlan) -> Path:
        self.ensure_initialized()
        pid = _validate_id(plan.plan_id, "plan_id")
        path = self.plans_dir / f"{pid}.json"
        atomic_write_json(path, plan.to_dict())
        return path

    def load_plan(self, plan_id: str) -> RestorePlan:
        pid = _validate_id(plan_id, "plan_id")
        path = self.plans_dir / f"{pid}.json"
        if not path.is_file():
            raise StorageError(f"Restore plan not found: {plan_id}")
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise IntegrityError(f"Corrupted restore plan {plan_id}: {exc}") from exc
        return RestorePlan.from_dict(raw)

    def save_transaction(self, tx: RestoreTransaction) -> Path:
        self.ensure_initialized()
        tid = _validate_id(tx.transaction_id, "transaction_id")
        path = self.transactions_dir / f"{tid}.json"
        atomic_write_json(path, tx.to_dict())
        return path

    def load_transaction(self, tx_id: str) -> RestoreTransaction:
        tid = _validate_id(tx_id, "transaction_id")
        path = self.transactions_dir / f"{tid}.json"
        if not path.is_file():
            raise StorageError(f"Transaction not found: {tx_id}")
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise IntegrityError(f"Corrupted transaction {tx_id}: {exc}") from exc
        return RestoreTransaction.from_dict(raw)

    def verify_integrity(self) -> dict[str, Any]:
        """Verify all snapshot manifests and every referenced content object hash."""
        snapshots = self.list_snapshots()
        checked_objects: set[str] = set()
        errors: list[str] = []
        for snap in snapshots:
            for comp in snap.components:
                for item in comp.items:
                    if item.sha256 in checked_objects:
                        continue
                    checked_objects.add(item.sha256)
                    try:
                        self.get_object(item.sha256, verify=True)
                    except (IntegrityError, ValidationError) as exc:
                        errors.append(f"{snap.snapshot_id}/{comp.component_id}/{item.key}: {exc}")

        total_store_bytes = 0
        if self.objects_dir.is_dir():
            for path in self.objects_dir.rglob("*"):
                if path.is_file():
                    total_store_bytes += path.stat().st_size

        return {
            "ok": len(errors) == 0,
            "store_root": str(self.root),
            "snapshots_checked": len(snapshots),
            "unique_objects_checked": len(checked_objects),
            "store_size_bytes": total_store_bytes,
            "errors": errors,
        }
