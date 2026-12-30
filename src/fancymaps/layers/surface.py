"""``Surface3D``: surfaces below the ground, from polygons with depths or from a top edge and a dip."""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Union

import geopandas as gpd
import numpy as np
import pandas as pd
import shapely
from shapely.geometry import MultiPolygon, Polygon

from ..style.colorby import ColorBy
from .deep import check_depth, has_depth, keep_with_depth
from .vector import DEPTH_UNITS, Layer, as_table, with_depth

#: column of the mean depth of each surface or band, in metres
DEPTH_COLUMN = "depth_m"
_VIRIDIS = ("#fde725", "#5ec962", "#21918c", "#3b528b", "#440154")


def dipping_polygon(line: Any, top: Union[float, np.ndarray], bottom: float, dip: float, azimuth: Optional[float], crs: Any) -> Polygon:
    """The plane that goes down from a top edge.

    Args:
        line: Top edge in a metric coordinate system.
        top: Depth of the edge, metres: one number, or one per vertex of the line.
        bottom: Depth of the lower edge, metres.
        dip: Angle below the horizontal, degrees, above 0 and up to 90.
        azimuth: Direction of the dip, degrees clockwise from north; default to the right of the line.
        crs: Only for error messages.

    Returns:
        Polygon with the depth in metres as Z.

    Raises:
        ValueError: Dip out of range or ``bottom`` not below ``top``.
    """
    if not 0 < dip <= 90:
        raise ValueError(f"dip is above 0 and up to 90 degrees, got {dip}")
    if not bottom > np.max(top):
        raise ValueError(f"bottom depth {bottom} m must be below the top depth {np.max(top)} m")
    edge = np.asarray(line.coords)[:, :2]
    if azimuth is None:
        dx, dy = edge[-1] - edge[0]
        azimuth = float(np.degrees(np.arctan2(dx, dy))) + 90
    angle = np.radians(azimuth)
    top = np.broadcast_to(np.asarray(top, float), len(edge))
    reach = np.zeros(len(edge)) if dip == 90 else (bottom - top) / np.tan(np.radians(dip))
    lower = edge + reach[:, None] * np.array([np.sin(angle), np.cos(angle)])
    ring = [(x, y, z) for (x, y), z in zip(edge, top)] + [(x, y, bottom) for x, y in lower[::-1]]
    return Polygon(ring)


def clip_band(ring: np.ndarray, low: float, high: float) -> np.ndarray:
    """Part of a ring ``[n, 3]`` whose Z lies between ``low`` and ``high`` (may be empty)."""
    for level, sign in ((low, 1.0), (high, -1.0)):
        kept: List[np.ndarray] = []
        for a, b in zip(ring, np.roll(ring, -1, axis=0)):
            da, db = sign * (a[2] - level), sign * (b[2] - level)
            if da >= 0:
                kept.append(a)
            if da * db < 0:
                kept.append(a + (b - a) * (da / (da - db)))
        ring = np.array(kept) if kept else np.empty((0, 3))
    return ring


def _value(row: pd.Series, given: Union[str, float, None], default: Optional[float]) -> Optional[float]:
    """A number, or the value of the named column."""
    if isinstance(given, str):
        return float(row[given])
    return default if given is None else float(given)


class Surface3D(Layer):
    """Surfaces below the ground, drawn with their depth.

    Give polygons with Z (depth, positive down) or lines (the top edge) with ``dip`` and ``bottom``.
    Features with no depth (no Z at all, or an empty ``top``, ``bottom``, ``dip`` or ``dip_direction`` cell)
    are left out, with a warning.

    Args:
        data: GeoDataFrame of polygons with Z, or of lines.
        top: Depth of the top edge of a line: number or column. Default 0.
        bottom: Depth of the lower edge of a line: number or column.
        dip: Dip angle of a line in degrees: number or column.
        dip_direction: Azimuth of the dip in degrees: number or column; default right of the line.
        depth_unit: Unit of Z, ``top`` and ``bottom``: ``"m"`` or ``"km"``.
        bands: Split each surface in this many depth bands, coloured by depth.
        z_is_depth: For lines, the top edge takes its depth at every vertex from the Z of the line,
            so a surface meets a :class:`~fancymaps.layers.lines.Lines` layer drawn from the same lines.
        depth_from: ``"ground"`` (below the local ground surface) or ``"sea"`` (below sea level).
        edge_width: Pixels of the outline; default 1.5 in 3D and 2.5 in 2D. 0 draws none.
        edge_opacity: Opacity of the outline, 0 to 1.
        fade: Boolean column. Surfaces where it is true fade out with depth and have no lower
            outline, for extents that are uncertain.
        fade_from: Depth where the fading starts, in ``depth_unit``; default the top of each surface.
        color: As in :class:`Layer`.
        opacity: Fill opacity.
        **kwargs: As in :class:`Layer`.

    Raises:
        ValueError: Wrong geometry, a polygon without Z, a line without ``dip`` and ``bottom``,
            ``z_is_depth`` with ``top`` or with lines without Z, or a wrong edge or ``fade`` option.
    """

    kind = "fill"
    deep = True

    def __init__(self, data: Any, top: Union[str, float, None] = None, bottom: Union[str, float, None] = None,
                 dip: Union[str, float, None] = None, dip_direction: Union[str, float, None] = None,
                 depth_unit: str = "m", bands: int = 0, color: Union[ColorBy, str] = "#b2571b",
                 opacity: float = 0.6, z_is_depth: bool = False, depth_from: str = "ground",
                 edge_width: Optional[float] = None, edge_opacity: float = 1.0, fade: Optional[str] = None,
                 fade_from: Optional[float] = None, **kwargs: Any) -> None:
        check_depth(depth_unit, depth_from)
        if z_is_depth and top is not None:
            raise ValueError("give either top= or z_is_depth=")
        if (edge_width is not None and edge_width < 0) or not 0 <= edge_opacity <= 1:
            raise ValueError("edge_width is not negative and edge_opacity is between 0 and 1")
        if fade_from is not None and fade is None:
            raise ValueError("fade_from needs fade=")
        self.depth_from, self.z_is_depth = depth_from, z_is_depth
        self.edge_width, self.edge_opacity, self.fade = edge_width, edge_opacity, fade
        table = as_table(data, kwargs.pop("level", None), kwargs.get("cell_column", "h3_cell"))
        name = kwargs.get("name") or type(self).__name__
        kwargs["name"] = name
        table = self._build(table, top, bottom, dip, dip_direction, DEPTH_UNITS[depth_unit], name)
        if fade is not None:
            table = self._mark_faded(table, fade, None if fade_from is None else fade_from * DEPTH_UNITS[depth_unit])
        if bands > 0:
            table = self._split(table, bands) if len(table) else table
            if not isinstance(color, ColorBy):
                color = ColorBy(DEPTH_COLUMN, ramp=list(_VIRIDIS), unit="m", label="common.depth")
        super().__init__(table, color=color, opacity=opacity, **kwargs)
        self.popup = [c for c in self.popup if c != "_fade"]

    def _build(self, table: gpd.GeoDataFrame, top: Any, bottom: Any, dip: Any, azimuth: Any, factor: float,
               name: str) -> gpd.GeoDataFrame:
        """Polygons with Z in metres, and the columns of their depths."""
        kinds = set(table.geometry.geom_type)
        if kinds <= {"Polygon", "MultiPolygon"}:
            if not table.geometry.has_z.all():
                raise ValueError("surface polygons need Z (depth) in every vertex, or give lines with dip and bottom")
            table = self._with_z(table, name)
            shapes = [shapely.transform(g, lambda c: c * [1, 1, factor], include_z=True) for g in table.geometry]
            out = table.set_geometry(gpd.GeoSeries(shapes, index=table.index, crs=4326))
        elif kinds <= {"LineString"}:
            if dip is None or bottom is None:
                raise ValueError("lines need dip= and bottom=")
            given = [c for c in (top, bottom, dip, azimuth) if isinstance(c, str) and c in table.columns]
            table = keep_with_depth(table, table[given].notna().all(axis=1), name)
            if self.z_is_depth and table.geometry.has_z.all():
                table = self._with_z(table, name)
            if table.empty:
                return table.assign(depth_top_m=[], depth_bottom_m=[], **{DEPTH_COLUMN: []})
            metric = table.estimate_utm_crs()
            lines = table.geometry.to_crs(metric)
            if self.z_is_depth and not lines.has_z.all():
                raise ValueError("z_is_depth needs Z in every line")
            tops = [np.asarray(line.coords)[:, 2] * factor if self.z_is_depth else _value(row, top, 0.0) * factor
                    for line, (_, row) in zip(lines, table.iterrows())]
            shapes = [dipping_polygon(line, edge, _value(row, bottom, None) * factor,
                                      _value(row, dip, None), _value(row, azimuth, None), metric)
                      for line, edge, (_, row) in zip(lines, tops, table.iterrows())]
            flat = gpd.GeoSeries(shapes, index=table.index, crs=metric).to_crs(4326)
            out = table.set_geometry(flat)
        else:
            raise ValueError(f"surfaces need polygons with Z or lines, got {sorted(kinds)}")
        z = [shapely.get_coordinates(g, include_z=True)[:, 2] for g in out.geometry]
        return out.assign(depth_top_m=[float(v.min()) for v in z], depth_bottom_m=[float(v.max()) for v in z],
                          **{DEPTH_COLUMN: [float(v.min() + v.max()) / 2 for v in z]})

    @staticmethod
    def _with_z(table: gpd.GeoDataFrame, name: str) -> gpd.GeoDataFrame:
        """Geometries with some Z; a partly known one raises."""
        z = [shapely.get_coordinates(g, include_z=True)[:, 2] for g in table.geometry]
        known = [has_depth(v) for v in z]
        if any(some and not np.isfinite(v).all() for some, v in zip(known, z)):
            raise ValueError(f"layer {name!r}: a vertex has no depth")
        return keep_with_depth(table, known, name)

    @staticmethod
    def _mark_faded(table: gpd.GeoDataFrame, column: str, start: Optional[float]) -> gpd.GeoDataFrame:
        """``_fade``: ``[start, end]`` depths in metres of the surfaces that fade, else None."""
        if column not in table.columns:
            raise ValueError(f"surfaces have no column {column!r}")
        known = table[column].dropna()
        if not known.map(lambda v: isinstance(v, (bool, np.bool_))).all():
            raise ValueError(f"column {column!r} holds true, false or nothing")
        ranges = [[top if start is None else start, bottom] if flag is not None and not pd.isna(flag) and flag else None
                  for flag, top, bottom in zip(table[column], table["depth_top_m"], table["depth_bottom_m"])]
        return table.assign(_fade=pd.Series(ranges, index=table.index, dtype=object))

    def extra(self) -> Dict[str, Any]:
        """Depths where a surface fades, in ``_fade``."""
        return {} if self.fade is None else {"_fade": self.table["_fade"]}

    def _split(self, table: gpd.GeoDataFrame, bands: int) -> gpd.GeoDataFrame:
        """One row per surface and depth band."""
        edges = np.linspace(table["depth_top_m"].min(), table["depth_bottom_m"].max(), bands + 1)
        rows, shapes = [], []
        for i, shape in enumerate(table.geometry):
            for low, high in zip(edges[:-1], edges[1:]):
                parts = []
                for polygon in getattr(shape, "geoms", [shape]):
                    ring = clip_band(np.asarray(polygon.exterior.coords)[:-1], low, high)
                    if len(ring) > 2 and np.ptp(ring[:, 2]) > 0:
                        parts.append(Polygon(ring))
                if parts:
                    rows.append((i, (low + high) / 2))
                    shapes.append(parts[0] if len(parts) == 1 else MultiPolygon(parts))
        out = table.drop(columns=table.geometry.name).iloc[[i for i, _ in rows]].reset_index(drop=True)
        out[DEPTH_COLUMN] = [d for _, d in rows]
        return gpd.GeoDataFrame(out, geometry=shapes, crs=4326)

    def legend_items(self) -> List[Dict[str, Any]]:
        """The colour, and the range of depths."""
        items = super().legend_items()
        if not len(self.table):
            return items
        return with_depth(items, self.name, float(self.table["depth_top_m"].min()), float(self.table["depth_bottom_m"].max()), self.depth_from)

    def spec(self) -> Dict[str, Any]:
        """Everything the page needs."""
        out = super().spec()
        depths = {c: "m" for c in ("depth_top_m", "depth_bottom_m", DEPTH_COLUMN)}
        out.update(type="deep", shape="surface", opacity=self.opacity, units=depths)
        if self.depth_from != "ground":
            out["from"] = self.depth_from
        if self.edge_width is not None:
            out["edgeWidth"] = self.edge_width
        if self.edge_opacity != 1:
            out["edgeOpacity"] = self.edge_opacity
        return out
