"""Application layer for DeskChronicle."""

from deskchronicle.application.diff import diff_snapshots
from deskchronicle.application.service import DeskChronicleService

__all__ = ["DeskChronicleService", "diff_snapshots"]
