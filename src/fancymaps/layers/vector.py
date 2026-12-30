"""The drawable layers of :class:`fancymaps.Map`."""
from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional, Sequence, Union

import geopandas as gpd
import numpy as np
import pandas as pd
import shapely
from shapely.geometry import Polygon

from ..map.encode import pack, round_floats, round_geometry
from ..map.popup import Popup
from ..style.colorby import ColorBy

DEFAULT_COLOR = "#2a6fdb"
#: metres per depth unit
DEPTH_UNITS = {"m": 1.0, "km": 1000.0}


def as_table(data: Any, level: Optional[str], cell_column: str) -> gpd.GeoDataFrame:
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
        opacity: 0 to 1; default 0.7. A given value is where the opacity slider of the controls starts.
        cell_column: Column of H3 cells of a table without geometry.
        info: Text behind the "i" button of the layer in the controls.
        visible: False starts the layer hidden; the controls show it.
        popup_all: A folded list of all the other columns under the popup.

    A popup column with ``{label: number}`` dicts is drawn as one bar per label.

    Raises:
        ValueError: No geometry, missing level, unknown column, or ``popup_all`` with a :class:`fancymaps.Popup`.
    """

    kind = "fill"
    #: drawn below the ground, with its depth
    deep = False
    info, visible, popup_all = "", True, False

    def __init__(self, data: Any, color: Union[ColorBy, str] = DEFAULT_COLOR, name: Optional[str] = None,
                 level: Optional[str] = None, popup: Union[Sequence[str], Popup, None] = None,
                 columns: Sequence[str] = (), opacity: Optional[float] = None, cell_column: str = "h3_cell",
                 info: str = "", visible: bool = True, popup_all: bool = False) -> None:
        if popup_all and isinstance(popup, Popup):
            raise ValueError("popup_all is for the plain popup; a Popup lists its own columns")
        self.info, self.visible, self.popup_all = info, visible, popup_all
        self.table = as_table(data, level, cell_column)
        self.name = name or level or type(self).__name__
        self.opacity = 0.7 if opacity is None else opacity
        #: the caller chose the opacity: the slider of the controls starts there
        self.opacity_given = opacity is not None
        if isinstance(color, str) and not color.startswith("#"):
            color = ColorBy(color)
        self.color = color
        self.scales: Dict[str, ColorBy] = {}
        if isinstance(color, ColorBy):
            self.add_scale(color)
        others = [c for c in self.table.columns if c != self.table.geometry.name]
        self.popup_js = None
        if isinstance(popup, Popup):
            self.popup_js = popup.fit(self.table).js()
            popup = None if popup.columns is None else list(dict.fromkeys([*popup.columns, *popup.tiles]))
        self.popup = list(others if popup is None else popup)
        self.columns = list(columns)
        for column in [*self.popup, *self.columns]:
            self._check(column)

    def add_scale(self, scale: ColorBy) -> ColorBy:
        """Fits a colour scale on a column of this layer and keeps the column in the page.

        Args:
            scale: Colour scale.

        Returns:
            The scale.

        Raises:
            ValueError: Unknown column.
        """
        self._check(scale.column)
        scale.fit(self.table[scale.column])
        self.scales[scale.column] = scale
        return scale

    def _check(self, column: str) -> None:
        """Raises for an unknown column."""
        if column not in self.table.columns:
            raise ValueError(f"layer {self.name!r} has no column {column!r}")

    def rest(self) -> List[str]:
        """Columns of the folded list of the popup.

        Returns:
            Every column not in the popup, with ``popup_all``; else none.
        """
        if not self.popup_all:
            return []
        skip = {self.table.geometry.name, *self.popup}
        return [c for c in self.table.columns if c not in skip and not str(c).startswith("_")]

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
        keep = dict.fromkeys([*self.popup, *self.columns, *self.scales, *self.rest()])
        if isinstance(self.color, ColorBy):
            keep[self.color.column] = None
            colors = self.color.colors(self.table[self.color.column])
        else:
            colors = [self.color] * len(self.table)
        props = pd.DataFrame({c: self.table[c] for c in keep}, index=self.table.index)
        props = _clean_dicts(round_floats(props)).assign(_color=colors, **self.extra())
        frame = gpd.GeoDataFrame(props, geometry=round_geometry(self.geometry().to_numpy()), crs=4326)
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
        data = self.geojson()
        out = {"id": self.name, "type": self.kind, "paint": self.paint(), "popup": self.popup,
               "data": data if self.deep else pack(data)}
        if self.scales:
            out["scales"] = {c: s.spec() for c, s in self.scales.items()}
        if isinstance(self.color, ColorBy):
            out["color"] = self.color.column
        if self.popup_all:
            out["rest"] = self.rest()
        if not self.visible:
            out["visible"] = False
        return out


def _plain_number(value: Any) -> Any:
    """A number as JSON writes it (None where unknown); anything else unchanged."""
    if isinstance(value, (bool, np.bool_)) or not isinstance(value, (int, float, np.integer, np.floating)):
        return None if value is pd.NA else value
    return float(f"{float(value):.7g}") if np.isfinite(value) else None


def _clean_dicts(table: pd.DataFrame) -> pd.DataFrame:
    """The table with the numbers inside dict cells safe for JSON."""
    for column in table.columns:
        if table[column].dtype == object and table[column].map(lambda v: isinstance(v, Mapping)).any():
            table[column] = table[column].map(
                lambda v: {str(k): _plain_number(x) for k, x in v.items()} if isinstance(v, Mapping) else v)
    return table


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
        return with_sizes(items, self.name, self.size, sizes)

    def paint(self) -> Dict[str, Any]:
        """Circle paint."""
        return {"circle-color": ["get", "_color"], "circle-radius": ["interpolate", ["linear"], ["zoom"], 10, ["*", FAR_SIZE, ["get", "_radius"]], 14, ["get", "_radius"]], "circle-opacity": self.opacity}


def with_sizes(items: List[Dict[str, Any]], name: str, column: str, sizes: List[List[float]]) -> List[Dict[str, Any]]:
    """Legend items with circle sizes ``[[diameter in pixels, value]]``; a plain layer item becomes their colour."""
    title = column.replace("_", " ").capitalize()
    scaled = items[0]["type"] != "layer"
    item = {"type": "circles", "title": title if scaled else f"{name}: {title.lower()}", "sizes": sizes, "layers": items[0]["layers"]}
    return [*items, item] if scaled else [{**item, "colors": items[0]["colors"]}]


def with_depth(items: List[Dict[str, Any]], name: str, top: float, bottom: float, reference: str = "ground") -> List[Dict[str, Any]]:
    """Legend items with the range of depths; a plain layer item becomes the swatch of the depth item."""
    item = {"type": "depth", "title": name, "range": [top, bottom], "layers": items[0]["layers"]}
    if reference != "ground":
        item["from"] = reference
    if items[0]["type"] == "layer":
        return [{**item, "shape": items[0]["shape"], "colors": items[0]["colors"]}, *items[1:]]
    return [*items, item]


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
