"""Options of the distribution panel: a weight column spread over the bins (or quantiles) of a value column."""
from __future__ import annotations

from typing import Dict, Mapping, Optional, Sequence

from .base import Panel

VIEWS = ("histogram", "curve")


class Distribution(Panel):
    """How the weight (people, area...) is spread over a column, or the mean of one column along another.

    Args:
        values: Columns that can be binned.
        weights: Columns that can be distributed (counts).
        labels: ``column -> text``.
        bins: Most bins of the histogram; their edges are round numbers.
        view: ``"histogram"`` or ``"curve"`` (group means by quantiles of the binned column).
        edges: Fixed bin edges of a column, ``column -> [lowest, ..., highest]``; others use equal, round widths between the 2nd and 98th percentile.
        aggregate: ``"mean"`` or ``"median"``.
        views: Views offered; a selector shows when more than one.
        info: ``column -> text`` of its info button.
        compare_toggle: A checkbox that enables "Compare with".
        colors: ``column -> colour per bin``.

    Raises:
        ValueError: No column given, or an unknown view or aggregate.
    """

    name = "distribution"
    title = "dist.title"
    files = ("shared/math.js", "shared/compare.js", "shared/distribution.js", "distribution.js")

    def __init__(self, values: Sequence[str], weights: Sequence[str], labels: Optional[Mapping[str, str]] = None, bins: int = 11,
                 view: str = "histogram", edges: Optional[Mapping[str, Sequence[float]]] = None, aggregate: str = "mean",
                 views: Sequence[str] = VIEWS, info: Optional[Mapping[str, str]] = None, compare_toggle: bool = False, colors: Optional[Mapping[str, Sequence[str]]] = None) -> None:
        if not values or not weights:
            raise ValueError("a distribution needs value columns and weight columns")
        if view not in VIEWS or aggregate not in ("mean", "median") or bins < 2:
            raise ValueError("view is histogram or curve, aggregate is mean or median, bins is at least 2")
        if view not in views or set(views) - set(VIEWS):
            raise ValueError("views are histogram and curve and include the view shown")
        self.views = list(views)
        self.info, self.compare_toggle = dict(info or {}), bool(compare_toggle)
        self.colors = {k: list(v) for k, v in (colors or {}).items()}
        for name, edge in (edges or {}).items():
            if len(edge) < 3 or list(edge) != sorted(edge):
                raise ValueError(f"edges of {name!r} must be at least 3 increasing numbers")
        self.values, self.weights, self.labels = list(values), list(weights), dict(labels or {})
        self.bins, self.view, self.aggregate = int(bins), view, aggregate
        self.edges: Dict[str, list] = {k: [float(x) for x in v] for k, v in (edges or {}).items()}

    def options(self) -> dict:
        """See :meth:`Panel.options`."""
        return {"values": self.values, "weights": self.weights, "labels": self.labels, "bins": self.bins, "view": self.view,
                "edges": self.edges, "aggregate": self.aggregate, "views": self.views,
                "info": self.info, "compareToggle": self.compare_toggle, "colors": self.colors}
