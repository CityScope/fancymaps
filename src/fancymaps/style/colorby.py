"""Colour by a column: the same scale for the layers, the legend and the controls."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Mapping, Optional, Sequence, Union

import numpy as np
import pandas as pd

#: red - yellow - green, low to high (as in the browser)
RDYLGN = ("#a50026", "#d73027", "#f46d43", "#fdae61", "#fee08b", "#ffffbf", "#d9ef8b", "#a6d96a", "#66bd63", "#1a9850", "#006837")
CATEGORICAL = ("#2a6fdb", "#e07b1a", "#2e8b57", "#c0392b", "#7b4fb3", "#8c6d3f", "#d64f92", "#4a8a96")
MISSING = "#999999"


@dataclass
class ColorBy:
    """Colour scale of a column.

    Args:
        column: Column name.
        ramp: Matplotlib map name or hex colours.
        domain: ``(low, high)``; default the 2nd and 98th percentiles.
        categories: Values, or ``{value: colour}``.
        label: Text in legend and controls.
    """

    column: str
    ramp: Union[str, Sequence[str]] = RDYLGN
    domain: Optional[tuple] = None
    categories: Optional[Union[Sequence, Mapping]] = None
    label: Optional[str] = None
    _fitted: Dict[str, Any] = field(default_factory=dict, repr=False)

    def fit(self, values: Any) -> "ColorBy":
        """Fixes the domain or categories from the values.

        Args:
            values: Column values.

        Returns:
            ``self``.
        """
        series = pd.Series(values)
        cats = self.categories
        if cats is None and not pd.api.types.is_numeric_dtype(series):
            cats = sorted(series.dropna().astype(str).unique())
        if cats is not None:
            if not isinstance(cats, Mapping):
                cats = {str(v): CATEGORICAL[i % len(CATEGORICAL)] for i, v in enumerate(cats)}
            self._fitted = {"categories": {str(k): c for k, c in cats.items()}}
            return self
        domain = self.domain
        if domain is None:
            x = series.to_numpy(float)
            x = x[np.isfinite(x)]
            domain = tuple(np.percentile(x, [2, 98])) if x.size else (0.0, 1.0)
        self._fitted = {"domain": [float(domain[0]), float(domain[1])]}
        return self

    def hex_ramp(self) -> List[str]:
        """The ramp as hex colours.

        Returns:
            Colours, low to high.
        """
        if not isinstance(self.ramp, str):
            return list(self.ramp)
        from matplotlib import colormaps
        from matplotlib.colors import to_hex

        return [to_hex(colormaps[self.ramp](t)) for t in np.linspace(0, 1, 11)]

    def colors(self, values: Any) -> List[str]:
        """Hex colour of every value (call :meth:`fit` first).

        Args:
            values: Column values.

        Returns:
            Colours; grey where missing.
        """
        cats = self._fitted.get("categories")
        if cats is not None:
            return [cats.get(str(v), MISSING) for v in values]
        lo, hi = self._fitted["domain"]
        ramp = np.array([[int(c[i:i + 2], 16) for i in (1, 3, 5)] for c in self.hex_ramp()], float)
        x = pd.to_numeric(pd.Series(values), errors="coerce").to_numpy(float)
        t = np.clip(np.nan_to_num((x - lo) / ((hi - lo) or 1.0)), 0, 1) * (len(ramp) - 1)
        i = np.minimum(t.astype(int), len(ramp) - 2)
        rgb = np.rint(ramp[i] + (ramp[i + 1] - ramp[i]) * (t - i)[:, None]).astype(int)
        return ["#%02x%02x%02x" % tuple(c) if np.isfinite(v) else MISSING for c, v in zip(rgb, x)]

    def spec(self) -> Dict[str, Any]:
        """Entry of the "Colour by" control.

        Returns:
            ``{"key", "label"?, "domain"/"ramp" or "categories"}``.
        """
        out: Dict[str, Any] = {"key": self.column, **self._fitted}
        if "domain" in out:
            out["ramp"] = self.hex_ramp()
        if self.label:
            out["label"] = self.label
        return out

    def legend_item(self) -> Dict[str, Any]:
        """Item of :class:`fancymaps.panels.Legend`.

        Returns:
            The item.
        """
        title = self.label or self.column.replace("_", " ").capitalize()
        if "categories" in self._fitted:
            return {"type": "categories", "title": title, "categories": self._fitted["categories"]}
        return {"type": "ramp", "title": title, "colors": self.hex_ramp(), "domain": self._fitted["domain"]}
