"""The statistics panel: one button and window that holds the tabs and the sample they are computed on."""
from __future__ import annotations

from typing import List, Mapping, Optional, Sequence

from .base import Panel, merge_scripts, require_keys


class StatsPanel(Panel):
    """A panel with tabs.

    Args:
        tabs: Panels shown as tabs (:class:`~.distribution.Distribution`, :class:`~.correlation.Correlation`, :class:`~.ranking.Ranking`...).
        sample: The table of :func:`fancymaps.sampling.sample_table`, shared by the tabs.
        default: Name of the tab open first.
        open: Whether the window starts open.
        compare: Other places: ``[{"key", "label", "sample", "results"?}]`` or ``[{"key", "label", "url"}]``.
        texts: Wording of this page, ``{lang: {key: text}}``.
        scopes: Named areas ``[{"key", "label"}]`` instead of whole area / view / selection.
        selectors: Extra selectors ``[{"key", "label", "options": [{"key", "label"}]}]``.
        css: Extra style of the window.

    Raises:
        ValueError: No tabs, two tabs with one name, or an unknown default.
    """

    name = "stats"
    title = "stats.title"
    files = ("stats.js",)

    def __init__(self, tabs: Sequence[Panel], sample: Optional[dict] = None, default: Optional[str] = None, open: bool = False, compare: Sequence[Mapping] = (),
                 texts: Optional[Mapping[str, Mapping[str, str]]] = None, scopes: Sequence[Mapping] = (), selectors: Sequence[Mapping] = (),
                 css: str = "") -> None:
        names = [t.name for t in tabs]
        if not tabs or len(set(names)) != len(names):
            raise ValueError("a statistics panel needs tabs with different names")
        if default is not None and default not in names:
            raise ValueError(f"unknown tab {default!r}")
        require_keys(compare, ["key", "label"], "compared place")
        require_keys(scopes, ["key", "label"], "scope")
        require_keys(selectors, ["key", "label", "options"], "selector")
        self.compare = [dict(c) for c in compare]
        self.texts, self.css = {k: dict(v) for k, v in (texts or {}).items()}, css
        self.scopes, self.selectors = [dict(s) for s in scopes], [dict(s) for s in selectors]
        self.tabs, self.sample, self.default, self.open = list(tabs), sample, default or names[0], open

    def options(self) -> dict:
        """See :meth:`Panel.options`."""
        return {"tabs": [t.payload() for t in self.tabs], "sample": self.sample, "default": self.default, "open": self.open, "compare": self.compare,
                "texts": self.texts, "scopes": self.scopes or None, "selectors": self.selectors, "css": self.css}

    def scripts(self) -> List[str]:
        """The files of the panel and of every tab.

        Returns:
            File names, once each.
        """
        return merge_scripts(super().scripts(), *(t.scripts() for t in self.tabs))
