"""``Lines``: solid or dashed, in pixels or metres, with symbols repeated along them, on the ground or below it."""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence

import numpy as np

from .deep import DeepLayer

WIDTH_UNITS = ("px", "m")
SYMBOLS = ("arrow", "tick", "triangle")
SIDES = ("left", "right")
#: metres per pixel at zoom 0 on the equator, with 512 pixel tiles
_M_PER_PIXEL = 78271.517
_MAX_ZOOM = 24


class Lines(DeepLayer):
    """Lines.

    Args:
        data: As in :class:`Layer`.
        width: In ``width_unit``.
        width_unit: ``"px"`` (screen pixels) or ``"m"`` (metres on the ground).
        dash: ``(dash, gap)`` in multiples of the width; None for a solid line.
        symbol: ``"arrow"`` (points along the line), ``"tick"`` or ``"triangle"`` (on one side),
            repeated along the line. For lines on the ground.
        symbol_spacing: Pixels between symbols.
        symbol_size: Pixels of a symbol.
        symbol_side: ``"left"`` or ``"right"`` of the drawing direction, or a column with these values
            (rows without one get no symbol). For ticks and triangles. Default left.
        **kwargs: As in :class:`DeepLayer` (``depth``, ``depth_unit``, ``z_is_depth``, ``depth_from``) and :class:`Layer`.

    Raises:
        ValueError: Unknown unit, symbol or side, a bad dash or size, or symbols on a layer with depths.
    """

    kind = "line"
    shape = "line"
    per_vertex = True

    def __init__(self, data: Any, width: float = 2.0, width_unit: str = "px", dash: Optional[Sequence[float]] = None,
                 symbol: Optional[str] = None, symbol_spacing: float = 40.0, symbol_size: float = 12.0,
                 symbol_side: Optional[str] = None, **kwargs: Any) -> None:
        self._check_style(width, width_unit, dash, symbol, symbol_spacing, symbol_size, symbol_side)
        super().__init__(data, **kwargs)
        if symbol and self.deep:
            raise ValueError("symbols are drawn on the ground; a layer with depths takes none")
        self.width, self.width_unit = width, width_unit
        self.dash = None if dash is None else [float(v) for v in dash]
        self.symbol, self.symbol_spacing, self.symbol_size = symbol, symbol_spacing, symbol_size
        self.sides = None if symbol in (None, "arrow") else self._sides(symbol_side or "left")

    @staticmethod
    def _check_style(width: float, width_unit: str, dash: Optional[Sequence[float]], symbol: Optional[str],
                     spacing: float, size: float, side: Optional[str]) -> None:
        """Raises for wrong drawing options."""
        if width_unit not in WIDTH_UNITS:
            raise ValueError(f"width_unit is one of {list(WIDTH_UNITS)}, got {width_unit!r}")
        if not width > 0:
            raise ValueError("width is positive")
        if dash is not None and (len(dash) != 2 or not all(v > 0 for v in dash)):
            raise ValueError("dash is (dash, gap), both positive")
        if symbol is not None and symbol not in SYMBOLS:
            raise ValueError(f"symbol is one of {list(SYMBOLS)}, got {symbol!r}")
        if spacing < 1 or not size > 0:
            raise ValueError("symbol_spacing is at least 1 pixel and symbol_size is positive")
        if side is not None and symbol in (None, "arrow"):
            raise ValueError("symbol_side is for ticks and triangles")

    def _sides(self, side: str) -> List[str]:
        """The side of every row: ``left``, ``right`` or ``none``."""
        if side in SIDES:
            return [side] * len(self.table)
        self._check(side)
        values = self.table[side]
        if not values.dropna().isin(SIDES).all():
            raise ValueError(f"column {side!r} holds {list(SIDES)} or nothing")
        return values.where(values.isin(SIDES), "none").tolist()

    def extra(self) -> Dict[str, Any]:
        """Side of the symbols in ``_side``."""
        return {} if self.sides is None else {"_side": np.array(self.sides, dtype=object)}

    def _line_width(self) -> Any:
        """MapLibre width; metres become pixels that double with every zoom, at the middle latitude."""
        if self.width_unit == "px" or not len(self.table):
            return self.width
        _, south, _, north = self.table.total_bounds
        at_zero = self.width / (_M_PER_PIXEL * float(np.cos(np.radians((south + north) / 2))))
        return ["interpolate", ["exponential", 2], ["zoom"], 0, at_zero, _MAX_ZOOM, at_zero * 2 ** _MAX_ZOOM]

    def paint(self) -> Dict[str, Any]:
        """Line paint."""
        paint = {"line-color": ["get", "_color"], "line-width": self._line_width(), "line-opacity": self.opacity}
        if self.dash:
            paint["line-dasharray"] = self.dash
        return paint

    def legend_items(self) -> List[Dict[str, Any]]:
        """As the base layer; a plain line shows its dash."""
        items = super().legend_items()
        if not self.dash:
            return items
        return [{**i, "dash": self.dash} if i.get("shape") == "line" else i for i in items]

    def spec(self) -> Dict[str, Any]:
        """Everything the page needs."""
        out = super().spec()
        if self.deep:
            out.update(width=self.width, opacity=self.opacity)
            if self.width_unit == "m":
                out["widthUnit"] = "m"
            if self.dash:
                out["dash"] = self.dash
        if self.symbol:
            out["symbol"] = {"shape": self.symbol, "spacing": self.symbol_spacing, "size": self.symbol_size}
        return out
