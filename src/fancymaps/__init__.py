"""Interactive maps of any spatial data."""
from __future__ import annotations

from importlib import import_module
from typing import Any

__version__ = "0.1.0"

_LAZY = {"Map": ".map.simple", "AreaPicker": ".aoi", "download": ".export", "ColorBy": ".style.colorby", "SAFE_COLORS": ".style.colorby", "Popup": ".map.popup",
         "View": ".views", "FilePicker": ".widgets", "ClassMatcher": ".widgets", "pick_file": ".widgets", "match_classes": ".widgets", "Arrows": ".layers.arrows", "pack_segments": ".layers.arrows", "Raster": ".layers.raster",
         "Surface3D": ".layers.surface", "Points": ".layers.deep", "Lines": ".layers.lines", "Section": ".panels.section",
         "TileBasemap": ".basemap.extra",
         **{n: ".layers.vector" for n in ("Polygons", "Hexagons", "Circles", "Buildings")}}

__all__ = sorted(_LAZY)


def __getattr__(name: str) -> Any:
    """Loads the public names on first use."""
    if name in _LAZY:
        return getattr(import_module(_LAZY[name], __name__), name)
    raise AttributeError(f"module 'fancymaps' has no attribute {name!r}")
