"""``Arrows``: vectors and dimension lines on features, told apart by line pattern, width and grey level."""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence

import geopandas as gpd
import numpy as np
import pandas as pd
from shapely.geometry import MultiLineString

from .vector import Layer, as_table

STYLES = ("arrow", "dimension")
_M_PER_DEGREE = 111320.0
#: end mark: share of the arrow length, at most this many metres
_HEAD_SHARE, _HEAD_MAX_M = 0.3, 6.0


def pack_segments(x1: float, y1: float, x2: float, y2: float, centre_x: float, centre_y: float) -> List[int]:
    """One segment as whole decimetres east and north of a centre.

    Args:
        x1: East of the start, metres in a projected system.
        y1: North of the start.
        x2: East of the end.
        y2: North of the end.
        centre_x: East of the centre of the bounding box of the feature.
        centre_y: North of that centre.

    Returns:
        ``[dx1, dy1, dx2, dy2]``; join several to give a feature several arrows.
    """
    return [round((v - c) * 10) for v, c in ((x1, centre_x), (y1, centre_y), (x2, centre_x), (y2, centre_y))]


def _marks(tail: np.ndarray, tip: np.ndarray, style: str, head_max: float) -> List[np.ndarray]:
    """End mark at ``tip`` of a segment in metres: an arrow head or a perpendicular tick."""
    along = tip - tail
    length = float(np.hypot(*along))
    if not length:
        return []
    u = along / length
    n = np.array([-u[1], u[0]])
    size = min(_HEAD_SHARE * length, head_max)
    if style == "dimension":
        return [np.array([tip + n * size / 2, tip - n * size / 2])]
    back = tip - u * size
    return [np.array([back + n * size * 0.6, tip, back - n * size * 0.6])]


class Arrows(Layer):
    """Arrows on features, drawn in grey (they are never coloured).

    Give either ``segments`` (a column of flat lists made with :func:`pack_segments`) or
    ``bearing`` (a column of degrees clockwise from north), which draws one arrow from the centre.

    Args:
        data: Features (their bounding box centre is the origin of the arrows).
        segments: Column of packed segments.
        bearing: Column of directions.
        length: Column of lengths in metres, for ``bearing``.
        length_m: Fixed length in metres, for ``bearing`` without ``length``.
        scale: Multiplies the ``length`` column.
        style: ``"arrow"`` or ``"dimension"``.
        bidirectional: Marks at both ends.
        width: Line width in pixels.
        dash: ``(dash, gap)`` in multiples of the width.
        gray: 0 (black) to 1 (white); mirrored in dark mode.
        head_max_m: Largest size of an end mark in metres; it is 30 % of the arrow up to this.
            Raise it (``float("inf")`` for no limit) for arrows of kilometres.
        **kwargs: As in :class:`Layer` (``name``, ``opacity``, ``popup``).

    Raises:
        ValueError: Neither or both of ``segments`` and ``bearing``, or unknown style or column.
    """

    kind = "line"

    def __init__(self, data: Any, segments: Optional[str] = None, bearing: Optional[str] = None,
                 length: Optional[str] = None, length_m: float = 14.0, scale: float = 1.0, style: str = "arrow",
                 bidirectional: bool = False, width: float = 2.2, dash: Optional[Sequence[float]] = None,
                 gray: float = 0.0, head_max_m: float = _HEAD_MAX_M, **kwargs: Any) -> None:
        if (segments is None) == (bearing is None):
            raise ValueError("give either segments= or bearing=")
        if style not in STYLES or not 0 <= gray <= 1:
            raise ValueError("style is arrow or dimension and gray is between 0 and 1")
        if not head_max_m > 0:
            raise ValueError("head_max_m is positive")
        table = as_table(data, kwargs.pop("level", None), kwargs.get("cell_column", "h3_cell"))
        for column in (segments, bearing, length):
            if column and column not in table.columns:
                raise ValueError(f"arrows have no column {column!r}")
        kwargs.setdefault("popup", [])
        given = kwargs.get("opacity") is not None
        kwargs["opacity"] = kwargs["opacity"] if given else 0.95
        level = int(round(255 * gray))
        table, self.lengths = self._build(table, segments, bearing, length, length_m, scale, style, bidirectional, head_max_m)
        super().__init__(table, color="#%02x%02x%02x" % (level, level, level), **kwargs)
        self.opacity_given = given
        self.style, self.bidirectional, self.width = style, bidirectional, width
        self.dash, self.gray = list(dash) if dash else None, gray

    @staticmethod
    def _build(table: gpd.GeoDataFrame, segments: Optional[str], bearing: Optional[str], length: Optional[str],
               length_m: float, scale: float, style: str, both: bool, head_max: float) -> tuple:
        """The table with the arrow lines as geometry, and the length of every arrow."""
        boxes = table.geometry.bounds.to_numpy()
        centres = np.column_stack([(boxes[:, 0] + boxes[:, 2]) / 2, (boxes[:, 1] + boxes[:, 3]) / 2])
        shapes, kept, lengths = [], [], []
        for i, (lon, lat) in enumerate(centres):
            row = table.iloc[i]
            if segments:
                flat = row[segments]
                if flat is None or (np.isscalar(flat) and pd.isna(flat)):
                    continue
                pairs = np.asarray(flat, float).reshape(-1, 2, 2) / 10
            else:
                angle, size = row[bearing], row[length] * scale if length else length_m
                if pd.isna(angle) or pd.isna(size) or size <= 0:
                    continue
                a = np.radians(float(angle))
                pairs = np.array([[[0, 0], [np.sin(a) * size, np.cos(a) * size]]])
            lines = []
            for tail, tip in pairs:
                lines.append(np.array([tail, tip]))
                lines += _marks(tail, tip, style, head_max)
                if both or style == "dimension":
                    lines += _marks(tip, tail, style, head_max)
                lengths.append(float(np.hypot(*(tip - tail))))
            if lines:
                per = np.array([_M_PER_DEGREE * np.cos(np.radians(lat)), _M_PER_DEGREE])
                shapes.append(MultiLineString([[tuple(p / per + (lon, lat)) for p in line] for line in lines]))
                kept.append(i)
        out = table.drop(columns=table.geometry.name).iloc[kept].reset_index(drop=True)
        return gpd.GeoDataFrame(out, geometry=shapes, crs=4326), np.array(lengths)

    def paint(self) -> Dict[str, Any]:
        """Line paint."""
        paint = {"line-color": self.color, "line-width": self.width, "line-opacity": self.opacity}
        if self.dash:
            paint["line-dasharray"] = self.dash
        return paint

    def legend_items(self) -> List[Dict[str, Any]]:
        """Name, line sample and the lengths in metres."""
        item = {"type": "arrows", "title": self.name, "gray": self.gray, "width": self.width, "dash": self.dash,
                "style": self.style, "bidirectional": self.bidirectional, "layers": [f"fm:{self.name}"]}
        if self.lengths.size:
            item["length"] = [round(float(self.lengths.min()), 1), round(float(self.lengths.max()), 1)]
        return [item]

    def spec(self) -> Dict[str, Any]:
        """Everything the page needs."""
        return {**super().spec(), "gray": self.gray}
