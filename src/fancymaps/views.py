"""``View``: a named set of layers, colours, popup columns, 3D and basemap, chosen in the controls."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping, Optional, Sequence, Union

from .style.colorby import ColorBy


@dataclass
class View:
    """One entry of the "View" dropdown of a :class:`fancymaps.Map`.

    Anything left as ``None`` is not changed by the view, except ``layers``: without ``layers``,
    ``arrows`` and ``rasters`` every layer is shown (but those with ``visible=False``).

    Args:
        name: Text in the dropdown.
        layers: Names of the layers shown; the others are hidden. ``None`` shows every layer
            that does not start hidden.
        color: Colour column: a name or :class:`~fancymaps.style.colorby.ColorBy` for the first
            layer, or ``{layer name: column}``. A hex colour ``"#888888"`` instead of a column
            draws that layer in one colour.
        arrows: Names of the :class:`~fancymaps.layers.arrows.Arrows` layers shown (the others are hidden).
        rasters: Names of the :class:`~fancymaps.layers.raster.Raster` layers shown (the others are hidden).
        popup: Columns of the popup: a list for the first layer, or ``{layer name: columns}``.
        three_d: Switch to 3D or 2D.
        basemap: Basemap to switch to.
        info: Text shown by the "i" button beside the dropdown.
        choices: ``{title: option}``, for example ``{"Source": "Survey", "Show": "Height"}``. The controls then
            show one selector per title in place of the "View" dropdown. All the views of a map need the same titles.
    """

    name: str
    layers: Optional[Sequence[str]] = None
    color: Union[str, ColorBy, Mapping, None] = None
    arrows: Optional[Sequence[str]] = None
    rasters: Optional[Sequence[str]] = None
    popup: Union[Sequence[str], Mapping, None] = None
    three_d: Optional[bool] = None
    basemap: Optional[str] = None
    info: str = ""
    choices: Optional[Mapping[str, str]] = None
