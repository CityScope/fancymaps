"""Options of the chart of the column that colours the map."""
from __future__ import annotations

from typing import Optional

from .base import Panel


class ColumnChart(Panel):
    """A chart of the active "Colour by" column: histogram, bars per category, or the cumulative
    share with the limits marked.

    Args:
        bins: Bars of a histogram.
        weight: Column whose sum fills the bars; default the number of features.
        open: Whether the window starts open.

    Raises:
        ValueError: Fewer than 2 bins.
    """

    name = "column"
    title = "chart.title"
    files = ("window.js", "column_chart.js")

    def __init__(self, bins: int = 20, weight: Optional[str] = None, open: bool = False) -> None:
        if bins < 2:
            raise ValueError(f"bins is at least 2, got {bins}")
        self.bins, self.weight, self.open = int(bins), weight, bool(open)

    def options(self) -> dict:
        """See :meth:`Panel.options`."""
        return {"bins": self.bins, "weight": self.weight, "open": self.open}
