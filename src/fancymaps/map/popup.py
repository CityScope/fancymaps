"""``Popup``: the card a click opens, adapted by options, own sections or a whole own card."""
from __future__ import annotations

import json
from typing import Any, Dict, Optional, Sequence, Union

import numpy as np
import pandas as pd

from ..i18n import script
from ..panels.shared import shared_parts

#: the built-in sections, in their default order
SECTIONS = ("head", "hero", "tiles", "stats")
_CALL = "FancyMaps.popup.kit.render(properties"


def _json(value: Any) -> str:
    """JSON safe inside a ``<script>``."""
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), default=str).replace("</", "<\\/")


class Popup:
    """What a click on a shape shows.

    Args:
        title: Header text.
        title_column: Column whose value is the header.
        subtitle: Second header line.
        subtitle_column: Column whose value is the second line.
        hero: Headline column, or ``{"column", "domain": (lo, hi), "color"}``.
        tiles: Columns shown as small figures.
        columns: Columns of the list; default every property of the shape.
        labels: ``{column: text}``.
        groups: ``{group name: regular expression on column names}``, in order.
        sections: Section names, built-in (:data:`SECTIONS`) or own, in order.
        percentiles: ``"view"`` (shapes on screen) and/or ``"all"`` (needs :meth:`fit`).
        style: CSS variables, e.g. ``{"--cp-head": "#333"}``.
        css_class: Extra class of the card.
        expanded: List open at once.
    """

    def __init__(self, title: str = "", title_column: Optional[str] = None, subtitle: str = "",
                 subtitle_column: Optional[str] = None, hero: Union[str, Dict[str, Any], None] = None,
                 tiles: Sequence[str] = (), columns: Optional[Sequence[str]] = None,
                 labels: Optional[Dict[str, str]] = None, groups: Optional[Dict[str, str]] = None,
                 sections: Sequence[str] = SECTIONS, percentiles: Sequence[str] = ("view", "all"),
                 style: Optional[Dict[str, str]] = None, css_class: str = "", expanded: bool = False) -> None:
        self.title, self.title_column = title, title_column
        self.subtitle, self.subtitle_column = subtitle, subtitle_column
        self.hero = {"column": hero} if isinstance(hero, str) else (dict(hero) if hero else None)
        self.tiles, self.columns = list(tiles), None if columns is None else list(columns)
        self.labels, self.groups = dict(labels or {}), dict(groups or {})
        self.sections, self.percentiles = list(sections), list(percentiles)
        self.style, self.css_class, self.expanded = dict(style or {}), css_class, expanded
        self.quantiles: Dict[str, list] = {}
        self.own: Dict[str, str] = {}
        self.card: Optional[str] = None

    def section(self, name: str, js: str, position: Optional[int] = None) -> "Popup":
        """Adds or replaces a section.

        Args:
            name: Its name.
            js: JavaScript ``function(ctx, kit)`` returning html (``ctx.row``, ``ctx.label(k)``, ``ctx.value(k)``).
            position: Place among the sections; default the end, or where it already is.

        Returns:
            ``self``.
        """
        self.own[name] = js
        if position is not None:
            self.sections = [s for s in self.sections if s != name]
            self.sections.insert(position, name)
        elif name not in self.sections:
            self.sections.append(name)
        return self

    def whole_card(self, js: str) -> "Popup":
        """Replaces the whole card.

        Args:
            js: JavaScript ``function(ctx, kit)`` returning html.

        Returns:
            ``self``.
        """
        self.card = js
        return self

    def fit(self, table: pd.DataFrame, points: int = 21) -> "Popup":
        """Keeps the quantiles of the numeric columns, for percentiles among all shapes.

        Args:
            table: Table of the shapes.
            points: Quantiles per column.

        Returns:
            ``self``.
        """
        shown = None if self.columns is None else {*self.columns, *self.tiles, *([self.hero["column"]] if self.hero else [])}
        for column in table.columns:
            if (shown is not None and column not in shown) or not pd.api.types.is_numeric_dtype(table[column]):
                continue
            values = np.asarray(table[column], dtype=float)
            values = values[np.isfinite(values)]
            if len(values) > 1:
                self.quantiles[str(column)] = np.quantile(values, np.linspace(0, 1, points)).tolist()
        if self.hero and "domain" not in self.hero and self.hero["column"] in self.quantiles:
            q = self.quantiles[self.hero["column"]]
            self.hero["domain"] = [q[0], q[-1]]
        return self

    def config(self) -> Dict[str, Any]:
        """The options as the page reads them (without own functions)."""
        return {
            "title": self.title, "title_column": self.title_column, "subtitle": self.subtitle,
            "subtitle_column": self.subtitle_column, "hero": self.hero and {"domain": [0, 100], **self.hero},
            "tiles": self.tiles, "columns": self.columns, "labels": self.labels,
            "groups": list(self.groups.items()), "sections": self.sections, "percentiles": self.percentiles,
            "quantiles": self.quantiles or None, "style": self.style, "css_class": self.css_class,
            "expanded": self.expanded,
        }

    def js(self) -> str:
        """The popup as ``function(properties){ return html; }``, for ``popup_js``."""
        own = "".join(f"c.own[{_json(k)}]=({v});" for k, v in self.own.items())
        card = f"c.card=({self.card});" if self.card else ""
        return (f"(function(){{var c={_json(self.config())};c.own={{}};{own}{card}"
                f"return function(properties){{return window.{_CALL},c);}};}})()")


def popup_script() -> str:
    """The script a page with a :class:`Popup` needs: texts, ``FancyMaps.t`` and the popup parts."""
    from .simple import FRONTEND

    files = "".join((FRONTEND / f).read_text(encoding="utf-8") for f in ("core.js", "i18n.js"))
    return script() + files + "".join(shared_parts("popup"))


def with_popup_script(page: str) -> str:
    """The page, with :func:`popup_script` in its head when it uses a :class:`Popup`.

    Args:
        page: HTML.

    Returns:
        HTML.
    """
    if f"window.{_CALL}" not in page:
        return page
    code = popup_script().replace("</script", "<\\/script")
    return page.replace("</head>", f"<script>{code}</script></head>", 1)


def add_to_folium(figure: Any, layers: Any) -> None:
    """Puts :func:`popup_script` in a folium page whose layers use a :class:`Popup`.

    Args:
        figure: ``folium.Map``.
        layers: The :class:`MapLayer` objects drawn.
    """
    if any(_CALL in (layer.popup_js or "") for layer in layers):
        import folium

        figure.get_root().header.add_child(folium.Element(f"<script>{popup_script()}</script>"), name="fm_popup")
