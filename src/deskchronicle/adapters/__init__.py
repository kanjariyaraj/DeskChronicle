"""Desktop adapters package."""

from deskchronicle.adapters.base import DesktopAdapter
from deskchronicle.adapters.compositors import (
    CinnamonAdapter,
    HyprlandAdapter,
    I3Adapter,
    NiriAdapter,
    SwayAdapter,
)
from deskchronicle.adapters.gnome import GnomeAdapter
from deskchronicle.adapters.kde import KdePlasmaAdapter
from deskchronicle.adapters.xdg import GenericXdgAdapter
from deskchronicle.adapters.xfce import XfceAdapter

__all__ = [
    "CinnamonAdapter",
    "DesktopAdapter",
    "GenericXdgAdapter",
    "GnomeAdapter",
    "HyprlandAdapter",
    "I3Adapter",
    "KdePlasmaAdapter",
    "NiriAdapter",
    "SwayAdapter",
    "XfceAdapter",
]
