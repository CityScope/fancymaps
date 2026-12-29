"""Options of the correlation panel.

The panel draws a correlation payload computed elsewhere (``pycensus.stats``), or computes plain and controlled correlations in the browser.
"""
from __future__ import annotations

from typing import Mapping, Optional, Sequence

from .base import Panel, require_keys


class Correlation(Panel):
    """Which columns go with a target column.

    Args:
        targets: Columns that can be explained; the first is selected.
        columns: Columns correlated with the target (live mode).
        weight: Column that weighs the rows.
        labels: ``column -> text``.
        results: ``{target: pycensus.stats.controlled.correlation(...)}``.
        control: Column held constant (density, say).
        count_columns: Columns that count people or things: they never set the scale of the bars.
        live: Compute gain and effect in the page when there is no stored result (needs ``control`` and H3 ids in the sample).
        info: ``column -> text`` of its info button.
        compare_toggle: A checkbox that enables "Compare with".

    Raises:
        ValueError: No target, or a result without ``variables`` and names.
    """

    name = "correlation"
    title = "cor.title"
    files = ("shared/compare.js", "shared/correlation.js", "math_heldout.js", "live.js", "localmap.js", "correlation_bars.js", "correlation.js")

    def __init__(self, targets: Sequence[str], columns: Sequence[str] = (), weight: str = "", labels: Optional[Mapping[str, str]] = None,
                 results: Optional[Mapping[str, Mapping]] = None, control: Optional[str] = None, count_columns: Sequence[str] = (), live: bool = True, info: Optional[Mapping[str, str]] = None, compare_toggle: bool = False) -> None:
        if not targets:
            raise ValueError("a correlation needs a target column")
        for target, result in (results or {}).items():
            if "variables" not in result:
                raise ValueError(f"the result of {target!r} lacks 'variables'")
            require_keys(result["variables"], ["name"], f"variable of {target!r}")
        self.targets, self.columns, self.weight = list(targets), list(columns), weight
        self.labels, self.results = dict(labels or {}), {k: dict(v) for k, v in (results or {}).items()}
        self.control, self.count_columns, self.live = control, list(count_columns), bool(live)
        self.info, self.compare_toggle = dict(info or {}), bool(compare_toggle)

    def options(self) -> dict:
        """See :meth:`Panel.options`."""
        return {"targets": self.targets, "columns": self.columns, "weight": self.weight, "labels": self.labels, "results": self.results,
                "control": self.control, "countColumns": self.count_columns, "live": self.live,
                "info": self.info, "compareToggle": self.compare_toggle}
