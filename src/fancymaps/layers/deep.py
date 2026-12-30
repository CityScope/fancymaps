"""Layers whose features may lie below the ground, and ``Points``."""
from __future__ import annotations

import warnings
from typing import Any, Dict, List, Optional, Sequence

import geopandas as gpd
import numpy as np
import pandas as pd
import shapely

from ..map.popup import Popup
from .vector import DEPTH_UNITS, Layer, as_table, with_depth, with_sizes

#: what depths are measured below
DEPTH_REFERENCES = ("ground", "sea")
SIZE_SCALES = ("sqrt", "linear")


def check_depth(depth_unit: str, depth_from: str) -> None:
    """Raises for an unknown depth unit or reference."""
    if depth_unit not in DEPTH_UNITS:
        raise ValueError(f"depth_unit is one of {sorted(DEPTH_UNITS)}, got {depth_unit!r}")
    if depth_from not in DEPTH_REFERENCES:
        raise ValueError(f"depth_from is one of {list(DEPTH_REFERENCES)}, got {depth_from!r}")


def has_depth(value: Any) -> bool:
    """True if a cell (a depth, or one per vertex) holds at least one number."""
    cells = np.atleast_1d(np.asarray(value, dtype=object)).ravel()
    return any(v is not None and v is not pd.NA and bool(np.isfinite(pd.to_numeric(v, errors="coerce"))) for v in cells)


def keep_with_depth(table: gpd.GeoDataFrame, known: Sequence[bool], name: str) -> gpd.GeoDataFrame:
    """The features with a known depth; warns with the number of the others."""
    known = np.asarray(known, bool)
    if known.all():
        return table
    warnings.warn(f"layer {name!r}: {int((~known).sum())} of {len(known)} features have no depth and are left out", stacklevel=3)
    return table[known].reset_index(drop=True)


class DeepLayer(Layer):
    """A layer whose features may lie below the ground.

    Depths are positive downwards and come from ``depth`` or from the Z of the geometries.
    Features without any depth are left out, with a warning.
    The page then draws the layer at its depth and shows the depth in the legend and the popup.

    Args:
        data: As in :class:`Layer`.
        depth: Column with the depth. A line may hold one list per row, with a depth for every vertex.
        depth_unit: ``"m"`` or ``"km"``.
        z_is_depth: Read the depth of every vertex from the Z coordinate of the geometry.
        depth_from: ``"ground"`` (below the local ground surface) or ``"sea"`` (below sea level).
        **kwargs: As in :class:`Layer`.

    Raises:
        ValueError: Unknown column, unit or reference, both ``depth`` and ``z_is_depth``,
            a geometry without Z, or a wrong number of depths.
    """

    shape = ""
    #: a column may hold one depth per vertex
    per_vertex = False

    def __init__(self, data: Any, depth: Optional[str] = None, depth_unit: str = "m", z_is_depth: bool = False,
                 depth_from: str = "ground", **kwargs: Any) -> None:
        check_depth(depth_unit, depth_from)
        if depth and z_is_depth:
            raise ValueError("give either depth= or z_is_depth=")
        if depth_from != "ground" and not (depth or z_is_depth):
            raise ValueError("depth_from needs depth= or z_is_depth=")
        columns = list(kwargs.pop("columns", ()))
        if depth or z_is_depth:
            name = kwargs.get("name") or kwargs.get("level") or type(self).__name__
            data = as_table(data, kwargs.pop("level", None), kwargs.get("cell_column", "h3_cell"))
            kwargs["name"] = name
            if depth in data.columns:
                data = keep_with_depth(data, [has_depth(v) for v in data[depth]], name)
            elif z_is_depth and shapely.has_z(data.geometry.to_numpy()).all():
                data = keep_with_depth(data, [has_depth(shapely.get_coordinates(g, include_z=True)[:, 2])
                                              for g in data.geometry], name)
        super().__init__(data, columns=columns + ([depth] if depth else []), **kwargs)
        self.depth, self.depth_unit, self.depth_from = depth, depth_unit, depth_from
        self.deep = bool(depth) or z_is_depth
        #: metres of depth of every vertex, one array per row; None with one depth per feature
        self.vertex_depths: Optional[List[np.ndarray]] = None
        if z_is_depth or (depth and any(np.ndim(v) > 0 for v in self.table[depth])):
            self._vertex_depths(z_is_depth)
        elif depth and not isinstance(kwargs.get("popup"), Popup) and depth not in self.popup:
            self.popup.append(depth)

    def _vertex_depths(self, from_z: bool) -> None:
        """Reads one depth per vertex and shows its range in the popup."""
        shapes = self.table.geometry.to_numpy()
        if from_z:
            if not shapely.has_z(shapes).all():
                raise ValueError(f"layer {self.name!r}: z_is_depth needs Z in every geometry")
            values = [shapely.get_coordinates(g, include_z=True)[:, 2] for g in shapes]
        else:
            if not self.per_vertex:
                raise ValueError(f"layer {self.name!r}: one depth per vertex is for lines")
            values = [np.atleast_1d(np.asarray(v, float)) for v in self.table[self.depth]]
            for row, (value, shape) in enumerate(zip(values, shapes)):
                count = int(shapely.get_num_coordinates(shape))
                if value.ndim != 1 or len(value) != count:
                    raise ValueError(f"layer {self.name!r}, row {row}: {count} vertices need {count} depths")
        if any(not np.isfinite(v).all() for v in values):
            raise ValueError(f"layer {self.name!r}: a vertex has no depth")
        self.vertex_depths = [v * DEPTH_UNITS[self.depth_unit] for v in values]
        self.table = self.table.assign(depth_top_m=[float(v.min()) for v in self.vertex_depths],
                                       depth_bottom_m=[float(v.max()) for v in self.vertex_depths])
        self.popup = [c for c in self.popup if c != self.depth]
        self.columns = [c for c in self.columns if c != self.depth]
        if self.popup_js is None:
            self.popup += [c for c in ("depth_top_m", "depth_bottom_m") if c not in self.popup]

    def rest(self) -> List[str]:
        """As :meth:`Layer.rest`, without the lists of depths per vertex."""
        return [c for c in super().rest() if self.vertex_depths is None or c != self.depth]

    def depths_m(self) -> np.ndarray:
        """Depths in metres, NaN where unknown.

        Returns:
            One value per row, or per vertex when the depths vary along the features.
        """
        if self.vertex_depths is not None:
            return np.concatenate(self.vertex_depths) if self.vertex_depths else np.empty(0)
        values = pd.to_numeric(self.table[self.depth], errors="coerce").to_numpy(float, na_value=np.nan)
        return values * DEPTH_UNITS[self.depth_unit]

    def geometry(self) -> gpd.GeoSeries:
        """Geometry, with the depth in metres as Z when the layer has depths.

        Returns:
            One per row.
        """
        shapes = super().geometry()
        if not self.deep:
            return shapes
        flat = shapely.force_2d(shapes.to_numpy())
        if self.vertex_depths is None:
            z = np.nan_to_num(self.depths_m())
            out = [shapely.force_3d(g, z=float(d)) for g, d in zip(flat, z)]
        else:
            out = []
            for g, d in zip(flat, self.vertex_depths):
                lifted = np.array([shapely.force_3d(g, z=0.0)], dtype=object)
                out.append(shapely.set_coordinates(lifted, np.column_stack([shapely.get_coordinates(g), d]))[0])
        return gpd.GeoSeries(out, crs=4326)

    def legend_items(self) -> List[Dict[str, Any]]:
        """The colour, and the range of depths."""
        items = super().legend_items()
        if not self.deep:
            return items
        known = self.depths_m()
        known = known[np.isfinite(known)]
        if not known.size:
            return items
        return with_depth(items, self.name, float(known.min()), float(known.max()), self.depth_from)

    def spec(self) -> Dict[str, Any]:
        """Everything the page needs."""
        out = super().spec()
        if self.deep:
            units = {self.depth: self.depth_unit} if self.vertex_depths is None else {"depth_top_m": "m", "depth_bottom_m": "m"}
            out.update(type="deep", shape=self.shape, units=units)
            if self.depth_from != "ground":
                out["from"] = self.depth_from
        return out


class Points(DeepLayer):
    """Points, of one radius or sized by a column.

    Args:
        data: As in :class:`Layer`.
        radius: Pixels.
        size: Numeric column that sets the radius instead. Rows without a value get the smallest.
        size_range: ``(smallest, largest)`` radius in pixels, with ``size``.
        size_scale: ``"sqrt"`` (area proportional to the value, from 0) or ``"linear"``
            (radius from the smallest value to the largest).
        drop_lines: In 3D, a thin line from the ground surface to every point. Needs depths.
        **kwargs: As in :class:`DeepLayer` (``depth``, ``depth_unit``, ``z_is_depth``, ``depth_from``) and :class:`Layer`.

    Raises:
        ValueError: Unknown size column or scale, a bad size range, or ``drop_lines`` without depths.
    """

    kind = "circle"
    shape = "point"

    def __init__(self, data: Any, radius: float = 4.0, size: Optional[str] = None, size_range: Sequence[float] = (2.0, 12.0),
                 size_scale: str = "sqrt", drop_lines: bool = False, **kwargs: Any) -> None:
        if size_scale not in SIZE_SCALES:
            raise ValueError(f"size_scale is one of {list(SIZE_SCALES)}, got {size_scale!r}")
        if len(size_range) != 2 or not 0 <= size_range[0] <= size_range[1]:
            raise ValueError("size_range is (smallest, largest) pixels")
        super().__init__(data, **kwargs)
        if size is not None:
            self._check(size)
            self.columns.append(size)
        if drop_lines and not self.deep:
            raise ValueError("drop_lines needs depth= or z_is_depth=")
        self.radius, self.size, self.size_scale = radius, size, size_scale
        self.size_range, self.drop_lines = (float(size_range[0]), float(size_range[1])), drop_lines

    def _sizes(self) -> tuple:
        """``(values, value of the smallest radius, value of the largest)``."""
        x = pd.to_numeric(self.table[self.size], errors="coerce").to_numpy(float, na_value=np.nan)
        known = x[np.isfinite(x)]
        if not known.size:
            return x, 0.0, 0.0
        return x, 0.0 if self.size_scale == "sqrt" else float(known.min()), float(known.max())

    def _radius_of(self, share: np.ndarray) -> np.ndarray:
        """Pixels of shares (0 to 1) of the value range."""
        small, large = self.size_range
        return small + (large - small) * (np.sqrt(share) if self.size_scale == "sqrt" else share)

    def extra(self) -> Dict[str, Any]:
        """Radius in ``_radius`` when sized by a column."""
        if self.size is None:
            return {}
        x, low, high = self._sizes()
        share = np.nan_to_num((x - low) / (high - low)) if high > low else np.zeros_like(x)
        return {"_radius": np.round(self._radius_of(np.clip(share, 0, 1)), 2)}

    def legend_items(self) -> List[Dict[str, Any]]:
        """The colour and depths, and the circle sizes."""
        items = super().legend_items()
        if self.size is None:
            return items
        _, low, high = self._sizes()
        if not high > low:
            return items
        shares = np.array([0.1, 0.5, 1.0] if self.size_scale == "sqrt" else [0.0, 0.5, 1.0])
        sizes = [[round(float(2 * r), 1), float(low + (high - low) * s)] for r, s in zip(self._radius_of(shares), shares)]
        if items[-1]["type"] == "layer":
            return [*items[:-1], *with_sizes(items[-1:], self.name, self.size, sizes)]
        title = self.size.replace("_", " ").capitalize()
        return [*items, {"type": "circles", "title": f"{self.name}: {title.lower()}", "sizes": sizes, "layers": items[0]["layers"]}]

    def paint(self) -> Dict[str, Any]:
        """Circle paint."""
        radius = self.radius if self.size is None else ["get", "_radius"]
        return {"circle-color": ["get", "_color"], "circle-radius": radius, "circle-opacity": self.opacity}

    def spec(self) -> Dict[str, Any]:
        """Everything the page needs."""
        out = super().spec()
        if self.deep:
            out.update(radius=self.radius, opacity=self.opacity)
            if self.drop_lines:
                out["dropLines"] = True
        return out
