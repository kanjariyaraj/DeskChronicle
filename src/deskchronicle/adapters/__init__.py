"""Desktop adapters package."""

from deskchronicle.adapters.base import DesktopAdapter
from deskchronicle.adapters.gnome import GnomeAdapter
from deskchronicle.adapters.xdg import GenericXdgAdapter

__all__ = ["DesktopAdapter", "GenericXdgAdapter", "GnomeAdapter"]
