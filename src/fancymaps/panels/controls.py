"""Options of the map controls (basemap, shape, opacity, overlays, colour by, 3D) and of the legend."""
from __future__ import annotations

from typing import Mapping, Optional, Sequence

from .base import Panel, require_keys


class Controls(Panel):
    """The round button and panel of map controls.

    Args:
        basemaps: ``key -> label`` of the basemaps offered (the basemap module applies them).
        basemap: The one selected.
        shapes: ``[{"key", "label", "layers": [map layer ids]}]``; one is shown at a time.
        overlays: ``[{"key", "label", "layers": [...], "on": bool}]`` checkboxes.
        opacity: Opacity of the shapes, 0 to 1.
        color_columns: Columns offered in "Colour by" and "Opacity by": ``[{"key", "label"?, "domain"?, "ramp"?, "categories"?}]``.
        three_d: ``{"terrain": tile url template, "extrude": [layer ids], "height": property}`` to show a 3D button, or None.

    Raises:
        ValueError: A shape, overlay or column lacks its key, or the opacity is out of range.
    """

    name = "controls"
    title = "controls.title"
    files = ("controls.js", "view3d.js", "legend.js")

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

    def options(self) -> dict:
        """See :meth:`Panel.options`."""
        return {"basemaps": self.basemaps, "basemap": self.basemap, "shapes": self.shapes, "overlays": self.overlays, "opacity": self.opacity,
                "colorColumns": self.color_columns, "threeD": self.three_d}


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
    files = ("legend.js",)

    def __init__(self, items: Sequence[Mapping] = (), follow: Optional[bool] = None) -> None:
        require_keys(items, ["type", "title"], "legend item")
        self.items = [dict(i) for i in items]
        self.follow = not self.items if follow is None else follow

    def options(self) -> dict:
        """See :meth:`Panel.options`."""
        return {"items": self.items, "follow": self.follow}
