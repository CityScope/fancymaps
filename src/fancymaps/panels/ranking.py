"""Options of the ranking panel: the units of one or more levels, ordered by a chosen column."""
from __future__ import annotations

from typing import List, Mapping, Optional, Sequence

from .base import Panel, require_keys


class Ranking(Panel):
    """A searchable, sortable list of places with a bar per row.

    Args:
        levels: ``{level: [{"id", "name", <column>..., "lon", "lat"}]}``; ``parent`` (a text shown after the name) is optional.
        columns: ``[{"key", "label"?, "percent"?: 1 (0-100) or 2 (0-1), "digits"?, "field"?: "{method}_{weight}", "additive"?}]``.
        level_labels: ``level -> text``.
        size_column: Column of the size filter (population, say); None for no filter.
        default_level: First level shown.
        default_column: First column ranked by.
        url: Folder or file the rows are fetched from instead of being embedded (``<url>`` returns ``levels``).

        weights: ``[{"key", "label"}]`` filling ``{weight}``.
        per: ``[{"key", "label", "column"?, "scale"?}]`` dividing additive columns; no column means the total.
        default_per: First "Per" shown.

    Raises:
        ValueError: No columns, no rows, a row without id or name, or an unknown default.
    """

    name = "ranking"
    title = "rank.title"
    files = ("shared/rank_list.js", "ranking.js")

    def __init__(self, levels: Mapping[str, Sequence[Mapping]], columns: Sequence[Mapping], level_labels: Optional[Mapping[str, str]] = None,
                 size_column: Optional[str] = None, default_level: Optional[str] = None, default_column: Optional[str] = None,
                 url: Optional[str] = None, weights: Sequence[Mapping] = (), per: Sequence[Mapping] = (),
                 default_per: Optional[str] = None) -> None:
        if not columns or not (levels or url):
            raise ValueError("a ranking needs columns and rows")
        require_keys(columns, ["key"], "column")
        for level, rows in levels.items():
            require_keys(rows, ["id", "name"], f"row of {level!r}")
        require_keys(weights, ["key"], "weight")
        require_keys(per, ["key"], "per")
        if default_per is not None and default_per not in [p["key"] for p in per]:
            raise ValueError(f"unknown per {default_per!r}")
        self.weights, self.per = [dict(w) for w in weights], [dict(p) for p in per]
        self.default_per = default_per or (self.per[0]["key"] if self.per else None)
        self.levels: dict[str, List[dict]] = {k: [dict(r) for r in v] for k, v in levels.items()}
        self.columns = [dict(c) for c in columns]
        keys = [c["key"] for c in self.columns]
        if default_column is not None and default_column not in keys:
            raise ValueError(f"unknown column {default_column!r}")
        if default_level is not None and self.levels and default_level not in self.levels:
            raise ValueError(f"unknown level {default_level!r}")
        self.level_labels, self.size_column, self.url = dict(level_labels or {}), size_column, url
        self.default_level = default_level or next(iter(self.levels), None)
        self.default_column = default_column or keys[0]

    def options(self) -> dict:
        """See :meth:`Panel.options`."""
        return {"levels": self.levels, "columns": self.columns, "levelLabels": self.level_labels, "sizeColumn": self.size_column,
                "level": self.default_level, "column": self.default_column, "url": self.url,
                "weights": self.weights, "per": self.per, "defaultPer": self.default_per}
