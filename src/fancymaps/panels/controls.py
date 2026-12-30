"""Options of the map controls (basemap, shape, opacity, overlays, colour by, 3D) and of the legend."""
from __future__ import annotations

from typing import Mapping, Optional, Sequence

from .base import Panel, require_keys

SECTIONS = ("view", "background", "shape", "overlays", "color", "rasters", "ground")
"""Blocks of the controls, top to bottom."""


class Controls(Panel):
    """The round button and panel of map controls.

    Args:
        basemaps: ``key -> label`` of the basemaps offered (the basemap module applies them).
        basemap: The one selected.
        shapes: ``[{"key", "label", "layers": [map layer ids]}]``; one is shown at a time.
        overlays: ``[{"key", "label", "layers": [...], "on": bool}]`` checkboxes.
        opacity: Opacity of the shapes, 0 to 1.
        color_columns: Columns offered in "Colour by" and "Opacity by": ``[{"key", "label"?, "domain"?, "ramp"?, "categories"?}]``.
        three_d: ``{"extrude": [layer ids], "height": property, "terrain": tile url template, "exaggeration": 1,
            "on": bool}`` (all optional) to show a 3D button, or None.

    A :class:`fancymaps.Map` also sets ``color_groups`` (colour by of further layers), ``views``
    (:class:`fancymaps.View`), ``deep`` (layers below the ground), ``hillshade`` (switch of the relief
    shading), ``raster_sliders`` (``[{"key", "title", "value"}]``), ``sections`` (blocks shown, from
    :data:`SECTIONS`, None for all) and ``open`` (start open).

    Raises:
        ValueError: A shape, overlay or column lacks its key, or the opacity is out of range.
    """

    name = "controls"
    title = "controls.title"
    files = ("controls.js", "views.js", "view3d.js", "legend.js", "legend_more.js")

    def __init__(self, basemaps: Optional[Mapping[str, str]] = None, basemap: Optional[str] = None, shapes: Sequence[Mapping] = (),
                 overlays: Sequence[Mapping] = (), opacity: float = 0.7, color_columns: Sequence[Mapping] = (), three_d: Optional[Mapping] = None) -> None:
        require_keys(shapes, ["key", "label", "layers"], "shape")
        require_keys(overlays, ["key", "label", "layers"], "overlay")
        require_keys(color_columns, ["key"], "colour column")
        if not 0 <= opacity <= 1:
            raise ValueError("opacity is between 0 and 1")
        self.basemaps, self.basemap = dict(basemaps or {}), basemap
        self.shapes, self.overlays = [dict(s) for s in shapes], [dict(o) for o in overlays]
        self.opacity, self.color_columns = opacity, [dict(c) for c in color_columns]
        self.three_d = None if three_d is None else dict(three_d)
        self.color_groups: list = []
        self.views: list = []
        self.deep = False
        self.hillshade = False
        self.raster_sliders: list = []
        self.sections: Optional[Sequence[str]] = None
        self.open = False

    def options(self) -> dict:
        """See :meth:`Panel.options`."""
        out = {"basemaps": self.basemaps, "basemap": self.basemap, "shapes": self.shapes, "overlays": self.overlays, "opacity": self.opacity,
               "colorColumns": self.color_columns, "threeD": self.three_d}
        extra = {"colorGroups": self.color_groups, "views": self.views, "deep": self.deep,
                 "hillshade": self.hillshade, "rasterSliders": self.raster_sliders,
                 "sections": self.sections, "open": self.open}
        return {**out, **{k: v for k, v in extra.items() if v}}


class Legend(Panel):
    """The legend box: fixed items, and the colour and opacity chosen in the controls when it follows them.

    Args:
        items: ``[{"type": "ramp"|"categories"|"circles"|"layer", "title", "colors"?, "domain"?, "categories"?, "sizes"?, "layers"?}]``;
            an item with ``layers`` (ids) is shown while one of them is on the map.
        follow: Follow the controls (default: when there are no items).

    Raises:
        ValueError: An item lacks its type or title.
    """

    name = "legend"
    title = ""
    files = ("legend.js", "legend_more.js")

    def __init__(self, items: Sequence[Mapping] = (), follow: Optional[bool] = None) -> None:
        require_keys(items, ["type", "title"], "legend item")
        self.items = [dict(i) for i in items]
        self.follow = not self.items if follow is None else follow

    def options(self) -> dict:
        """See :meth:`Panel.options`."""
        return {"items": self.items, "follow": self.follow}
