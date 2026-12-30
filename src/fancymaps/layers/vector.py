"""The drawable layers of :class:`fancymaps.Map`."""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence, Union

import geopandas as gpd
import numpy as np
import pandas as pd
from shapely.geometry import Polygon

from ..map.popup import Popup
from ..style.colorby import ColorBy

DEFAULT_COLOR = "#2a6fdb"


def _as_table(data: Any, level: Optional[str], cell_column: str) -> gpd.GeoDataFrame:
    """A GeoDataFrame in EPSG:4326 from a table, H3 cells or a GeoHierarchy level."""
    if hasattr(data, "get_level"):
        if level is None:
            raise ValueError("a GeoHierarchy needs level=")
        data = data.get_level(level)
    if hasattr(data, "to_pandas") and not isinstance(data, pd.DataFrame):
        data = data.to_pandas()
    if not isinstance(data, gpd.GeoDataFrame):
        data = pd.DataFrame(data)
        if "geometry" in data.columns:
            geometry = data["geometry"]
            if len(geometry) and isinstance(geometry.iloc[0], (bytes, bytearray)):
                geometry = gpd.GeoSeries.from_wkb(geometry)
        elif cell_column in data.columns:
            geometry = [_cell_polygon(c) for c in data[cell_column]]
        else:
            raise ValueError("the table has no geometry and no H3 cell column")
        data = gpd.GeoDataFrame(data.drop(columns="geometry", errors="ignore"), geometry=list(geometry), crs=4326)
    data = data.to_crs(4326) if data.crs is not None else data.set_crs(4326)
    return data[data.geometry.notna() & ~data.geometry.is_empty].reset_index(drop=True)


def _cell_polygon(cell: Any) -> Polygon:
    """Boundary of an H3 cell given as text or integer."""
    import h3

    text = cell if isinstance(cell, str) else h3.int_to_str(int(cell))
    return Polygon([(lon, lat) for lat, lon in h3.cell_to_boundary(text)])


class Layer:
    """Base of the drawable layers.

    Args:
        data: GeoDataFrame, table with WKB or H3 cells, or GeoHierarchy.
        color: :class:`ColorBy`, column name or hex colour.
        name: Name on the map.
        level: GeoHierarchy level.
        popup: Columns shown on click (default all), or a :class:`fancymaps.Popup`.
        columns: Extra columns kept, e.g. for "Colour by".
        opacity: 0 to 1.

    Raises:
        ValueError: No geometry, missing level or unknown column.
    """

    kind = "fill"

    def __init__(self, data: Any, color: Union[ColorBy, str] = DEFAULT_COLOR, name: Optional[str] = None,
                 level: Optional[str] = None, popup: Union[Sequence[str], Popup, None] = None,
                 columns: Sequence[str] = (), opacity: float = 0.7, cell_column: str = "h3_cell") -> None:
        self.table = _as_table(data, level, cell_column)
        self.name = name or level or type(self).__name__
        self.opacity = opacity
        if isinstance(color, str) and not color.startswith("#"):
            color = ColorBy(color)
        self.color = color
        if isinstance(color, ColorBy):
            self._check(color.column)
            color.fit(self.table[color.column])
        others = [c for c in self.table.columns if c != self.table.geometry.name]
        self.popup_js = None
        if isinstance(popup, Popup):
            self.popup_js = popup.fit(self.table).js()
            popup = None if popup.columns is None else list(dict.fromkeys([*popup.columns, *popup.tiles]))
        self.popup = list(others if popup is None else popup)
        self.columns = list(columns)
        for column in [*self.popup, *self.columns]:
            self._check(column)

    def _check(self, column: str) -> None:
        """Raises for an unknown column."""
        if column not in self.table.columns:
            raise ValueError(f"layer {self.name!r} has no column {column!r}")

    def geometry(self) -> gpd.GeoSeries:
        """Drawn geometry.

        Returns:
            One per row.
        """
        return self.table.geometry

    def extra(self) -> Dict[str, Any]:
        """Properties added to every feature.

        Returns:
            ``{property: values}``.
        """
        return {}

    def paint(self) -> Dict[str, Any]:
        """MapLibre paint.

        Returns:
            Paint properties.
        """
        return {"fill-color": ["get", "_color"], "fill-opacity": self.opacity, "fill-outline-color": "#ffffff"}

    def geojson(self) -> Dict[str, Any]:
        """Features with their colour in ``_color``.

        Returns:
            A FeatureCollection.
        """
        keep = dict.fromkeys([*self.popup, *self.columns])
        if isinstance(self.color, ColorBy):
            keep[self.color.column] = None
            colors = self.color.colors(self.table[self.color.column])
        else:
            colors = [self.color] * len(self.table)
        props = pd.DataFrame({c: self.table[c] for c in keep}, index=self.table.index)
        props = props.assign(_color=colors, **self.extra())
        frame = gpd.GeoDataFrame(props, geometry=self.geometry().to_numpy(), crs=4326)
        return frame.to_geo_dict(na="null", drop_id=True)

    def legend_items(self) -> List[Dict[str, Any]]:
        """What the legend says of this layer: its colour scale, else its name with its colours.

        Returns:
            Items of :class:`fancymaps.panels.Legend`.
        """
        layers = [f"fm:{self.name}", f"fm:{self.name}-3d"]
        if isinstance(self.color, ColorBy):
            item = self.color.legend_item()
            own = item.get("categories")
            if own is None or any(k != c for k, c in own.items()):
                return [{**item, "column": self.color.column, "layers": layers}]
            colors = list(own.values())   # each feature holds its own colour
        else:
            colors = [self.color]
        return [{"type": "layer", "title": self.name, "shape": self.kind, "colors": colors[:6], "layers": layers}]

    def spec(self) -> Dict[str, Any]:
        """Everything the page needs.

        Returns:
            The layer as JSON-serialisable values.
        """
        return {"id": self.name, "type": self.kind, "paint": self.paint(), "popup": self.popup, "data": self.geojson()}


class Polygons(Layer):
    """Filled polygons."""


class Hexagons(Layer):
    """H3 cells (from geometry or the cell column)."""


FAR_SIZE = 0.35      # of a circle at zoom 10


class Circles(Layer):
    """A circle at each centroid, area proportional to ``size``.

    Args:
        data: As in :class:`Layer`.
        size: Numeric column.
        radius: ``(smallest, largest)`` pixels from zoom 14 on; smaller below, ``FAR_SIZE`` of it at zoom 10.
        **kwargs: As in :class:`Layer`.
    """

    kind = "circle"

    def __init__(self, data: Any, size: str, radius: tuple = (2.0, 20.0), **kwargs: Any) -> None:
        super().__init__(data, **kwargs)
        self._check(size)
        self.size, self.radius = size, radius

    def geometry(self) -> gpd.GeoSeries:
        """Centroids."""
        utm = self.table.estimate_utm_crs()
        return self.table.geometry.to_crs(utm).centroid.to_crs(4326)

    def extra(self) -> Dict[str, Any]:
        """Radius in ``_radius``."""
        x = np.nan_to_num(pd.to_numeric(self.table[self.size], errors="coerce").to_numpy(float)).clip(0)
        share = np.sqrt(x / x.max()) if x.size and x.max() > 0 else np.zeros_like(x)
        low, high = self.radius
        return {"_radius": np.round(low + (high - low) * share, 2)}

    def legend_items(self) -> List[Dict[str, Any]]:
        """The colour scale, and the circle sizes with their values."""
        top = pd.to_numeric(self.table[self.size], errors="coerce").max()
        items = super().legend_items()
        if not top > 0:
            return items
        low, high = self.radius
        sizes = [[round(2 * (low + (high - low) * share ** 0.5), 1), float(top) * share] for share in (0.1, 0.5, 1)]
        size = self.size.replace("_", " ").capitalize()
        scaled = items[0]["type"] != "layer"
        item = {"type": "circles", "title": size if scaled else f"{self.name}: {size.lower()}", "sizes": sizes, "layers": items[0]["layers"]}
        return [*items, item] if scaled else [{**item, "colors": items[0]["colors"]}]

    def paint(self) -> Dict[str, Any]:
        """Circle paint."""
        return {"circle-color": ["get", "_color"], "circle-radius": ["interpolate", ["linear"], ["zoom"], 10, ["*", FAR_SIZE, ["get", "_radius"]], 14, ["get", "_radius"]], "circle-opacity": self.opacity}


class Points(Layer):
    """Points of one radius.

    Args:
        data: As in :class:`Layer`.
        radius: Pixels.
        **kwargs: As in :class:`Layer`.
    """

    kind = "circle"

    def __init__(self, data: Any, radius: float = 4.0, **kwargs: Any) -> None:
        super().__init__(data, **kwargs)
        self.radius = radius

    def paint(self) -> Dict[str, Any]:
        """Circle paint."""
        return {"circle-color": ["get", "_color"], "circle-radius": self.radius, "circle-opacity": self.opacity}


class Lines(Layer):
    """Lines.

    Args:
        data: As in :class:`Layer`.
        width: Pixels.
        **kwargs: As in :class:`Layer`.
    """

    kind = "line"

    def __init__(self, data: Any, width: float = 2.0, **kwargs: Any) -> None:
        super().__init__(data, **kwargs)
        self.width = width

    def paint(self) -> Dict[str, Any]:
        """Line paint."""
        return {"line-color": ["get", "_color"], "line-width": self.width, "line-opacity": self.opacity}


class Buildings(Layer):
    """Footprints, extruded in 3D.

    Args:
        data: Footprints.
        height: Height column in metres.
        default_height: Used where missing.
        **kwargs: As in :class:`Layer`.
    """

    def __init__(self, data: Any, height: str = "height_m", default_height: float = 6.0, **kwargs: Any) -> None:
        kwargs.setdefault("color", "#b8b0a8")
        super().__init__(data, **kwargs)
        self.height, self.default_height = height, default_height

    def extra(self) -> Dict[str, Any]:
        """Height in ``_height``."""
        if self.height not in self.table.columns:
            return {"_height": np.full(len(self.table), self.default_height)}
        h = pd.to_numeric(self.table[self.height], errors="coerce").to_numpy(float)
        return {"_height": np.where(np.isfinite(h) & (h > 0), h, self.default_height)}
