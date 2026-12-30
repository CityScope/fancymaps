"""The backgrounds a :class:`fancymaps.Map` offers besides the OpenFreeMap styles."""
from __future__ import annotations

from typing import Any, Dict, Sequence, Tuple, Union

from ..basemap import BASEMAP_STYLES
from ..basemap.extra import SATELLITE, TileBasemap

PRESETS = ("satellite", "bw")


def _one(item: Union[str, TileBasemap]) -> Tuple[str, str, Any]:
    """``(key, label, style)`` of a preset or of tiles."""
    if isinstance(item, TileBasemap):
        return item.name, item.name, item.style()
    if item == "satellite":
        return item, SATELLITE.name, SATELLITE.style()
    if item == "bw":
        return item, "basemap.bw", {"url": BASEMAP_STYLES["positron"], "gray": True}
    raise ValueError(f"basemaps are {list(PRESETS)} or TileBasemap objects, got {item!r}")


def backgrounds(basemap: Union[str, TileBasemap], extra: Sequence[Union[str, TileBasemap]]) -> Tuple[str, Dict[str, tuple]]:
    """Resolves the chosen and the further backgrounds.

    Args:
        basemap: Key, style URL or tiles selected at start.
        extra: Further presets or tiles offered.

    Returns:
        ``(key or URL of the selected one, {key: (label, style)})``.

    Raises:
        ValueError: An unknown preset, or a name used twice.
    """
    items = [extra] if isinstance(extra, (str, TileBasemap)) else list(extra)
    if (isinstance(basemap, TileBasemap) or basemap in PRESETS) and basemap not in items:
        items.insert(0, basemap)
    out: Dict[str, tuple] = {}
    for item in items:
        key, label, style = _one(item)
        if key in BASEMAP_STYLES or key in out:
            raise ValueError(f"two basemaps named {key!r}")
        out[key] = (label, style)
    return (basemap.name if isinstance(basemap, TileBasemap) else basemap), out
