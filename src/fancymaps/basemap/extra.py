"""Further backgrounds of :class:`fancymaps.Map`: raster tiles of any provider and satellite imagery."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Sequence, Union


@dataclass(frozen=True)
class TileBasemap:
    """A background of raster tiles.

    Args:
        name: Text in the basemap dropdown.
        tiles: URL template with ``{z}``, ``{x}`` and ``{y}``, or several for the same tiles.
        attribution: Credit required by the provider, shown on the map.
        max_zoom: Deepest zoom of the tiles; they are enlarged beyond it.
        tile_size: Pixels of a tile.
        gray: Draw in black and white.

    Raises:
        ValueError: No name, attribution or tile template.
    """

    name: str
    tiles: Union[str, Sequence[str]]
    attribution: str
    max_zoom: int = 19
    tile_size: int = 256
    gray: bool = False

    def __post_init__(self) -> None:
        if not self.name or not self.attribution:
            raise ValueError("a tile basemap needs a name and the attribution of its provider")
        urls = self._urls()
        if not urls or not all("{z}" in u or "{quadkey}" in u or "{bbox-epsg-3857}" in u for u in urls):
            raise ValueError("tiles is a URL template with {z}, {x} and {y}")

    def _urls(self) -> List[str]:
        """The templates as a list."""
        return [self.tiles] if isinstance(self.tiles, str) else list(self.tiles)

    def style(self) -> Dict[str, Any]:
        """The MapLibre style of these tiles.

        Returns:
            A style document.
        """
        source = {"type": "raster", "tiles": self._urls(), "tileSize": self.tile_size, "maxzoom": self.max_zoom, "attribution": self.attribution}
        layer: Dict[str, Any] = {"id": "base-tiles", "type": "raster", "source": "base-tiles"}
        if self.gray:
            layer["paint"] = {"raster-saturation": -1}
        return {"version": 8, "sources": {"base-tiles": source}, "layers": [layer]}


SATELLITE = TileBasemap(
    "basemap.satellite",
    "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
    "Imagery &copy; Esri, Maxar, Earthstar Geographics, and the GIS User Community")
