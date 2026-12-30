"""Options of the vertical section: a line drawn on the map and what lies near it, by distance and depth."""
from __future__ import annotations

from typing import Optional, Sequence

from .base import Panel

WIDTHS_M = (10, 25, 50, 100, 250, 500, 1000)


class Section(Panel):
    """A button that draws a section along a line clicked on the map.

    The section shows, against the distance along the line: features with depth at their depth,
    surfaces where the line cuts them, buildings at their height and other polygons at ground level.

    Args:
        width_m: Features this far from the line or nearer are shown.
        widths: Widths offered in the window.

    Raises:
        ValueError: A width that is not positive.
    """

    name = "section"
    title = "section.title"
    files = ("window.js", "section.js")

    def __init__(self, width_m: float = 100, widths: Optional[Sequence[float]] = None) -> None:
        values = sorted({float(v) for v in (widths or WIDTHS_M)} | {float(width_m)})
        values = [int(v) if v.is_integer() else v for v in values]
        if values[0] <= 0:
            raise ValueError(f"widths must be positive, got {values[0]}")
        self.width_m, self.widths = next(v for v in values if v == width_m), values

    def options(self) -> dict:
        """See :meth:`Panel.options`."""
        return {"width": self.width_m, "widths": self.widths}
