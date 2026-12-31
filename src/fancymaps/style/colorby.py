"""Colour by a column: the same scale for the layers, the legend and the controls."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Mapping, Optional, Sequence, Union

import numpy as np
import pandas as pd

#: red - yellow - green, low to high (as in the browser)
RDYLGN = ("#a50026", "#d73027", "#f46d43", "#fdae61", "#fee08b", "#ffffbf", "#d9ef8b", "#a6d96a", "#66bd63", "#1a9850", "#006837")
CATEGORICAL = ("#2a6fdb", "#e07b1a", "#0072b2", "#d55e00", "#7b4fb3", "#8c6d3f", "#d64f92", "#4a8a96")
#: colours of a few categories that stay apart for colour-blind readers (Okabe and Ito)
SAFE_COLORS = ("#0072b2", "#e69f00", "#009e73", "#cc79a7", "#56b4e9", "#d55e00", "#f0e442", "#000000")
MISSING = "#999999"
#: good to bad, safe for colour-blind readers (blue, yellow, orange-red)
THRESHOLD = ("#0072b2", "#f0e442", "#d55e00")
#: ``{value: (label key, colour)}`` of a boolean column
BOOLEANS = {"false": ("common.no", "#0072b2"), "true": ("common.yes", "#d55e00")}


def category_key(value: Any) -> str:
    """A value as the browser writes it (``true``, ``1``, ``1.5``, the text itself).

    Args:
        value: A cell.

    Returns:
        The key of its category.
    """
    if isinstance(value, (bool, np.bool_)):
        return "true" if value else "false"
    if isinstance(value, (float, np.floating)) and float(value).is_integer():
        return str(int(value))
    return str(value)


def _is_boolean(series: pd.Series) -> bool:
    """True if every known value is a boolean."""
    known = series.dropna()
    return len(known) > 0 and (pd.api.types.is_bool_dtype(known) or known.map(lambda v: isinstance(v, (bool, np.bool_))).all())


def _rgb(colors: Sequence[str]) -> np.ndarray:
    """``[n, 3]`` array of hex colours."""
    return np.array([[int(c[i:i + 2], 16) for i in (1, 3, 5)] for c in colors], float)


def _ramp_at(colors: Sequence[str], t: float) -> str:
    """Hex colour at ``t`` (0 to 1) of an even ramp."""
    rgb = _rgb(colors)
    at = np.linspace(0, 1, len(rgb))
    return "#%02x%02x%02x" % tuple(int(round(np.interp(t, at, rgb[:, k]))) for k in range(3))


@dataclass
class ColorBy:
    """Colour scale of a column.

    A numeric column is coloured along ``ramp``, or from good to bad around ``limits``. Text and
    boolean columns are coloured by category. Missing values are grey and shown as "no data".

    Args:
        column: Column name.
        ramp: Matplotlib map name or hex colours. With ``limits``, the colours from good to bad.
        domain: ``(low, high)``; default the 2nd and 98th percentiles.
        categories: Values, or ``{value: colour}``.
        label: Text in legend and controls.
        limits: One number or increasing numbers; the colour turns at each of them.
        worse: With ``limits``, ``"high"`` if values above them are worse, else ``"low"``.
        unit: Unit written after the values.
        digits: Decimals written; default a short form.
        labels: ``{value: text}`` of the categories.
        order: Categories listed first, in this order.
        missing: Colour of the missing values.

    Raises:
        ValueError: Unordered limits or unknown ``worse``.
    """

    column: str
    ramp: Union[str, Sequence[str]] = RDYLGN
    domain: Optional[tuple] = None
    categories: Optional[Union[Sequence, Mapping]] = None
    label: Optional[str] = None
    limits: Union[float, Sequence[float], None] = None
    worse: str = "high"
    unit: str = ""
    digits: Optional[int] = None
    labels: Optional[Mapping] = None
    order: Optional[Sequence] = None
    missing: str = MISSING
    _fitted: Dict[str, Any] = field(default_factory=dict, repr=False)

    def __post_init__(self) -> None:
        if self.limits is not None:
            self.limits = [float(v) for v in np.atleast_1d(np.asarray(self.limits, dtype=float))]
            if not self.limits or any(b <= a for a, b in zip(self.limits, self.limits[1:])):
                raise ValueError(f"limits must be increasing numbers, got {self.limits}")
        if self.worse not in ("high", "low"):
            raise ValueError(f"worse is 'high' or 'low', got {self.worse!r}")

    def fit(self, values: Any) -> "ColorBy":
        """Fixes the domain or categories from the values.

        Args:
            values: Column values.

        Returns:
            ``self``.
        """
        series = pd.Series(values)
        missing = bool(series.isna().any())
        cats, labels = self.categories, {category_key(k): str(v) for k, v in (self.labels or {}).items()}
        boolean = cats is None and _is_boolean(series)
        if boolean:
            cats = {k: color for k, (_, color) in BOOLEANS.items()}
            labels = {**{k: key for k, (key, _) in BOOLEANS.items()}, **labels}
        if cats is None and not pd.api.types.is_numeric_dtype(series):
            cats = sorted({category_key(v) for v in series.dropna()})
        if cats is not None:
            if not isinstance(cats, Mapping):
                cats = {category_key(v): CATEGORICAL[i % len(CATEGORICAL)] for i, v in enumerate(cats)}
            cats = {category_key(k): c for k, c in cats.items()}
            first = [category_key(v) for v in self.order or ()]
            keys = [k for k in first if k in cats] + [k for k in cats if k not in first]
            self._fitted = {"categories": {k: cats[k] for k in keys}}
            if labels:
                self._fitted["labels"] = labels
        else:
            x = series.to_numpy(float, na_value=np.nan)
            x = x[np.isfinite(x)]
            domain = self.domain
            if domain is None:
                domain = tuple(np.percentile(x, [2, 98])) if x.size else (0.0, 1.0)
            self._fitted = {"domain": [float(domain[0]), float(domain[1])]}
            if self.limits:
                self._fit_limits()
        if missing:
            self._fitted["missing"] = self.missing
        return self

    def _fit_limits(self) -> None:
        """Puts colour stops at the ends of the domain and at every limit."""
        low, high = self._fitted["domain"]
        limits = self.limits
        span = (high - low) or abs(limits[0]) or 1.0
        low = low if low < limits[0] else limits[0] - span / 2
        high = high if high > limits[-1] else limits[-1] + span / 2
        anchors = [low, *limits, high]
        colors = list(THRESHOLD if self.ramp == RDYLGN else self.hex_ramp())
        stops = [_ramp_at(colors, i / (len(anchors) - 1)) for i in range(len(anchors))]
        if self.worse == "low":
            stops = stops[::-1]
        self._fitted = {"domain": [low, high], "limits": limits, "stops": [[v, c] for v, c in zip(anchors, stops)], "worse": self.worse}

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
            return [self.missing if pd.isna(v) else cats.get(category_key(v), self.missing) for v in values]
        x = pd.to_numeric(pd.Series(values), errors="coerce").to_numpy(float, na_value=np.nan)
        stops = self._fitted.get("stops")
        if stops:
            anchors, ramp = [v for v, _ in stops], _rgb([c for _, c in stops])
            rgb = np.stack([np.interp(np.nan_to_num(x), anchors, ramp[:, k]) for k in range(3)], axis=1)
        else:
            lo, hi = self._fitted["domain"]
            ramp = _rgb(self.hex_ramp())
            t = np.clip(np.nan_to_num((x - lo) / ((hi - lo) or 1.0)), 0, 1) * (len(ramp) - 1)
            i = np.minimum(t.astype(int), len(ramp) - 2)
            rgb = ramp[i] + (ramp[i + 1] - ramp[i]) * (t - i)[:, None]
        rgb = np.rint(rgb).astype(int)
        return ["#%02x%02x%02x" % tuple(c) if np.isfinite(v) else self.missing for c, v in zip(rgb, x)]

    def formats(self) -> Dict[str, Any]:
        """How the values are written: unit, decimals and category labels.

        Returns:
            The options that differ from plain numbers and text.
        """
        out: Dict[str, Any] = {}
        if self.unit:
            out["unit"] = self.unit
        if self.digits is not None:
            out["digits"] = self.digits
        if "labels" in self._fitted:
            out["labels"] = self._fitted["labels"]
        return out

    def spec(self) -> Dict[str, Any]:
        """Entry of the "Colour by" control.

        Returns:
            ``{"key", "label"?, "domain"/"ramp" or "categories", ...}``.
        """
        out: Dict[str, Any] = {"key": self.column, **self._fitted, **self.formats()}
        if "stops" in out:
            out["ramp"] = [c for _, c in out["stops"]]
        elif "domain" in out:
            out["ramp"] = self.hex_ramp()
        if self.label:
            out["label"] = self.label
        return out

    def legend_item(self) -> Dict[str, Any]:
        """Item of :class:`fancymaps.panels.Legend`.

        Returns:
            The item.
        """
        name = self.column
        if self.unit and name.endswith(f"_{self.unit}"):   # the unit is written after the title
            name = name[: -len(self.unit) - 1]
        item: Dict[str, Any] = {"title": self.label or name.replace("_", " ").capitalize(), **self.formats()}
        fitted = self._fitted
        if "categories" in fitted:
            item.update(type="categories", categories=fitted["categories"])
        elif "stops" in fitted:
            item.update(type="ramp", colors=[c for _, c in fitted["stops"]], domain=fitted["domain"],
                        stops=fitted["stops"], limits=fitted["limits"])
        else:
            item.update(type="ramp", colors=self.hex_ramp(), domain=fitted["domain"])
        if "missing" in fitted:
            item["missing"] = fitted["missing"]
        return item
