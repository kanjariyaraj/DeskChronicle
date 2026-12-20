"""Versioned, checksummed, script-free `.dstate` profile archives with strict security guards."""

from __future__ import annotations

import io
import json
import re
import tarfile
from pathlib import Path
from typing import Any

from deskchronicle.domain.models import (
    EnvironmentInfo,
    IntegrityError,
    PolicyError,
    Snapshot,
    ValidationError,
    utc_now_iso,
)
from deskchronicle.security.paths import validate_relative_path
from deskchronicle.storage.store import LocalStore, atomic_write_bytes, sha256_bytes

DSTATE_FORMAT_VERSION = 1
MAX_ARCHIVE_ENTRIES = 5000
MAX_SINGLE_FILE_BYTES = 25 * 1024 * 1024
MAX_TOTAL_UNCOMPRESSED_BYTES = 250 * 1024 * 1024
MAX_COMPRESSION_RATIO = 50.0

_OBJ_ENTRY_RE = re.compile(r"^objects/([0-9a-f]{64})$")


def _build_compatibility_report(
    source_env: EnvironmentInfo,
    target_env: EnvironmentInfo | None = None,
    snapshot: Snapshot | None = None,
) -> dict[str, Any]:
    hints: list[str] = []
    if source_env.desktop_family == "gnome":
        hints.append("GNOME dconf settings are additive on restore and require an active D-Bus bus.")
    if source_env.desktop_family == "kde":
        hints.append("KDE Plasma caches .rc files in memory; offline/TTY restore is safer.")
    if target_env is not None:
        if source_env.desktop_family != target_env.desktop_family:
            hints.append(
                f"Source desktop ({source_env.desktop_family}) differs from target "
                f"({target_env.desktop_family}); use migration preview before applying."
            )
        if source_env.session_type != target_env.session_type:
            hints.append(
                f"Session type differs ({source_env.session_type} -> {target_env.session_type})."
            )
        if source_env.architecture != target_env.architecture:
            hints.append(
                f"Architecture differs ({source_env.architecture} -> {target_env.architecture})."
            )

    portable_items = 0
    if snapshot is not None:
        portable_items = sum(1 for c in snapshot.components for i in c.items if i.portable)

    return {
        "source_os_id": source_env.os_id,
        "source_os_version": source_env.os_version,
        "source_architecture": source_env.architecture,
        "source_desktop_family": source_env.desktop_family,
        "source_desktop_version": source_env.desktop_version,
        "source_session_type": source_env.session_type,
        "portable_items_count": portable_items,
        "hints": hints,
        "no_executable_scripts": True,
    }


def _add_bytes_to_tar(tar: tarfile.TarFile, arcname: str, data: bytes) -> None:
    info = tarfile.TarInfo(name=arcname)
    info.size = len(data)
    info.mode = 0o644
    info.mtime = 0  # deterministic archive output
    info.uid = 0
    info.gid = 0
    info.uname = ""
    info.gname = ""
    tar.addfile(info, io.BytesIO(data))


def export_profile(
    store: LocalStore,
    snapshot_id: str,
    output_path: Path,
    *,
    license_id: str = "",
    provenance_note: str = "",
) -> dict[str, Any]:
    """Export a snapshot into a deterministic, checksummed `.dstate` archive."""
    snapshot = store.load_snapshot(snapshot_id)
    object_hashes: dict[str, str] = {}
    blob_payloads: dict[str, bytes] = {}

    for comp in snapshot.components:
        for item in comp.items:
            if item.sha256 in blob_payloads:
                continue
            payload = store.get_object(item.sha256, verify=True)
            if len(payload) > MAX_SINGLE_FILE_BYTES:
                raise PolicyError(
                    f"Item {item.key} exceeds export size limit ({MAX_SINGLE_FILE_BYTES} B)."
                )
            blob_payloads[item.sha256] = payload
            object_hashes[item.sha256] = item.sha256

    manifest: dict[str, Any] = {
        "format": "deskchronicle-dstate",
        "format_version": DSTATE_FORMAT_VERSION,
        "min_reader_version": DSTATE_FORMAT_VERSION,
        "exported_at": utc_now_iso(),
        "license": license_id.strip(),
        "provenance_note": provenance_note.strip(),
        "secret_warnings_count": len(snapshot.secret_warnings),
        "executable_scripts_included": False,
        "object_hashes": sorted(object_hashes.keys()),
        "snapshot": snapshot.to_dict(),
    }
    compatibility = _build_compatibility_report(snapshot.environment, snapshot=snapshot)

    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz", compresslevel=6) as tar:
        _add_bytes_to_tar(
            tar,
            "manifest.json",
            (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode("utf-8"),
        )
        _add_bytes_to_tar(
            tar,
            "compatibility.json",
            (json.dumps(compatibility, indent=2, sort_keys=True) + "\n").encode("utf-8"),
        )
        for digest in sorted(blob_payloads.keys()):
            _add_bytes_to_tar(tar, f"objects/{digest}", blob_payloads[digest])

    archive_bytes = buf.getvalue()
    resolved_out = output_path.expanduser()
    atomic_write_bytes(resolved_out, archive_bytes, mode=0o600)

    return {
        "output_path": str(resolved_out),
        "snapshot_id": snapshot.snapshot_id,
        "format_version": DSTATE_FORMAT_VERSION,
        "archive_sha256": sha256_bytes(archive_bytes),
        "archive_bytes": len(archive_bytes),
        "objects_exported": len(blob_payloads),
        "secret_warnings_count": len(snapshot.secret_warnings),
    }


def _read_and_validate_archive(
    archive_path: Path,
) -> tuple[dict[str, Any], dict[str, Any], dict[str, bytes]]:
    if not archive_path.is_file():
        raise ValidationError(f"Profile archive not found: {archive_path}")

    compressed_size = archive_path.stat().st_size
    if compressed_size == 0:
        raise ValidationError("Profile archive is empty.")

    seen_names: set[str] = set()
    total_uncompressed = 0
    raw_manifest: bytes | None = None
    raw_compat: bytes | None = None
    objects: dict[str, bytes] = {}

    try:
        with tarfile.open(archive_path, mode="r:gz") as tar:
            members = tar.getmembers()
            if len(members) > MAX_ARCHIVE_ENTRIES:
                raise PolicyError(
                    f"Archive exceeds maximum entry count ({MAX_ARCHIVE_ENTRIES})."
                )

            for info in members:
                # Reject links, directories, FIFOs, sockets, devices
                if info.issym() or info.islnk():
                    raise PolicyError(f"Links are forbidden in .dstate archives: {info.name!r}")
                if not info.isreg():
                    raise PolicyError(
                        f"Only regular files are allowed in .dstate archives: {info.name!r}"
                    )

                clean_name = validate_relative_path(info.name)
                if clean_name in seen_names:
                    raise PolicyError(f"Duplicate archive entry rejected: {clean_name!r}")
                seen_names.add(clean_name)

                if info.size < 0 or info.size > MAX_SINGLE_FILE_BYTES:
                    raise PolicyError(
                        f"Archive entry exceeds single-file limit: {clean_name!r}"
                    )
                total_uncompressed += info.size
                if total_uncompressed > MAX_TOTAL_UNCOMPRESSED_BYTES:
                    raise PolicyError(
                        f"Archive exceeds total uncompressed limit "
                        f"({MAX_TOTAL_UNCOMPRESSED_BYTES} B)."
                    )
                if compressed_size > 0 and (total_uncompressed / compressed_size) > MAX_COMPRESSION_RATIO:
                    raise PolicyError(
                        "Archive compression ratio exceeds safety limit (possible decompression bomb)."
                    )

                extracted = tar.extractfile(info)
                if extracted is None:
                    raise IntegrityError(f"Could not read archive entry: {clean_name!r}")
                data = extracted.read(MAX_SINGLE_FILE_BYTES + 1)
                if len(data) != info.size or len(data) > MAX_SINGLE_FILE_BYTES:
                    raise IntegrityError(f"Size mismatch reading archive entry: {clean_name!r}")

                if clean_name == "manifest.json":
                    raw_manifest = data
                elif clean_name == "compatibility.json":
                    raw_compat = data
                else:
                    match = _OBJ_ENTRY_RE.match(clean_name)
                    if not match:
                        raise PolicyError(
                            f"Unexpected entry rejected (no scripts/extras allowed): {clean_name!r}"
                        )
                    digest = match.group(1)
                    actual = sha256_bytes(data)
                    if actual != digest:
                        raise IntegrityError(
                            f"Object hash mismatch for {clean_name}: got {actual}"
                        )
                    objects[digest] = data
    except (tarfile.TarError, OSError, EOFError) as exc:
        raise IntegrityError(f"Invalid or corrupted .dstate archive: {exc}") from exc

    if raw_manifest is None:
        raise ValidationError("Profile archive is missing manifest.json.")

    try:
        manifest = json.loads(raw_manifest.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise IntegrityError(f"Malformed manifest.json: {exc}") from exc

    if not isinstance(manifest, dict) or manifest.get("format") != "deskchronicle-dstate":
        raise ValidationError("Archive manifest format identifier is invalid.")
    min_reader = int(manifest.get("min_reader_version", 999))
    if min_reader > DSTATE_FORMAT_VERSION:
        raise ValidationError(
            f"Profile requires reader version {min_reader}; supported max is {DSTATE_FORMAT_VERSION}."
        )
    if manifest.get("executable_scripts_included", False):
        raise PolicyError("Profiles declaring executable scripts are rejected by policy.")

    compat: dict[str, Any] = {}
    if raw_compat is not None:
        try:
            loaded = json.loads(raw_compat.decode("utf-8"))
            if isinstance(loaded, dict):
                compat = loaded
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise IntegrityError(f"Malformed compatibility.json: {exc}") from exc

    # Verify every hash referenced by manifest & snapshot exists in archive
    declared_hashes = set(str(h) for h in manifest.get("object_hashes", []))
    missing_declared = declared_hashes - set(objects.keys())
    if missing_declared:
        raise IntegrityError(
            f"Archive missing declared object(s): {', '.join(sorted(missing_declared)[:5])}"
        )

    snapshot = Snapshot.from_dict(dict(manifest.get("snapshot", {})))
    for comp in snapshot.components:
        for item in comp.items:
            if item.sha256 not in objects:
                raise IntegrityError(
                    f"Archive missing object {item.sha256} required by {comp.component_id}/{item.key}"
                )

    return manifest, compat, objects


def inspect_profile(
    archive_path: Path,
    *,
    target_env: EnvironmentInfo | None = None,
) -> dict[str, Any]:
    """Validate and inspect a `.dstate` profile without importing or modifying anything."""
    manifest, compat, objects = _read_and_validate_archive(archive_path)
    snapshot = Snapshot.from_dict(dict(manifest["snapshot"]))
    live_compat = _build_compatibility_report(
        snapshot.environment,
        target_env=target_env,
        snapshot=snapshot,
    )
    return {
        "valid": True,
        "archive_path": str(archive_path),
        "format_version": manifest.get("format_version"),
        "exported_at": manifest.get("exported_at"),
        "license": manifest.get("license", ""),
        "provenance_note": manifest.get("provenance_note", ""),
        "snapshot_id": snapshot.snapshot_id,
        "snapshot_name": snapshot.name,
        "components": [c.component_id for c in snapshot.components],
        "objects_verified": len(objects),
        "secret_warnings_count": len(snapshot.secret_warnings),
        "archive_compatibility": compat,
        "target_compatibility": live_compat,
    }


def import_profile(
    store: LocalStore,
    archive_path: Path,
    *,
    target_env: EnvironmentInfo | None = None,
) -> dict[str, Any]:
    """Validate and import a `.dstate` profile into `store` WITHOUT applying it to $HOME."""
    manifest, _compat, objects = _read_and_validate_archive(archive_path)
    snapshot = Snapshot.from_dict(dict(manifest["snapshot"]))

    for digest, payload in objects.items():
        stored_digest, _ = store.put_object(payload)
        if stored_digest != digest:
            raise IntegrityError(f"Imported object digest mismatch for {digest}")

    store.save_snapshot(snapshot)
    compat = _build_compatibility_report(
        snapshot.environment,
        target_env=target_env,
        snapshot=snapshot,
    )
    return {
        "imported": True,
        "snapshot_id": snapshot.snapshot_id,
        "snapshot_name": snapshot.name,
        "objects_imported": len(objects),
        "components": [c.component_id for c in snapshot.components],
        "secret_warnings_count": len(snapshot.secret_warnings),
        "compatibility": compat,
        "note": (
            "Profile imported into local store only. Run 'deskchronicle restore plan "
            f"{snapshot.snapshot_id}' to preview before applying."
        ),
    }
