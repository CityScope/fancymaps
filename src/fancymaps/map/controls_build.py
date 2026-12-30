"""The controls of a :class:`fancymaps.Map`, built from its layers and views."""
from __future__ import annotations

import re
from typing import Any, Dict, List, Mapping, Optional, Sequence, Union

from ..basemap import BASEMAP_STYLES
import pandas as pd

from ..layers.arrows import Arrows
from ..layers.lines import Lines
from ..layers.raster import Raster
from ..layers.vector import Buildings, Layer
from ..panels import Controls
from ..style.colorby import ColorBy

BASEMAP_TEXTS = {"positron": "basemap.positron", "bright": "basemap.bright", "liberty": "basemap.liberty", "dark": "basemap.dark"}
TERRARIUM = "https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png"


def layer_ids(layer: Layer) -> List[str]:
    """Ids of a layer on the page; buildings also have their extruded copy, some lines their symbols."""
    base = f"fm:{layer.name}"
    if isinstance(layer, Buildings):
        return [base, f"{base}-3d"]
    return [base, f"{base}-sym"] if isinstance(layer, Lines) and layer.symbol else [base]


def share_scales(layers: Sequence[Layer]) -> None:
    """Fits every :class:`ColorBy` object used by several layers on the values of all of them."""
    users: Dict[int, tuple] = {}
    for layer in layers:
        for scale in layer.scales.values():
            users.setdefault(id(scale), (scale, []))[1].append(layer)
    for scale, shared in users.values():
        if len(shared) > 1:
            scale.fit(pd.concat([layer.table[scale.column] for layer in shared], ignore_index=True))


def _find(layers: Sequence[Layer], name: str, what: str) -> Layer:
    """The layer of a name."""
    for layer in layers:
        if layer.name == name:
            return layer
    raise ValueError(f"{what} names no layer {name!r}; layers: {[la.name for la in layers]}")


def _scale(layer: Layer, column: Any) -> ColorBy:
    """A colour column of a layer, fitted."""
    if isinstance(column, ColorBy):
        return layer.add_scale(column)
    if column in layer.scales:
        return layer.scales[column]
    return layer.add_scale(ColorBy(column))


def colour_choices(layers: Sequence[Layer], requests: Sequence[tuple]) -> Dict[str, List[str]]:
    """Fits every colour column asked for by :meth:`fancymaps.Map.controls`.

    Args:
        layers: Layers of the map.
        requests: ``(layer name or None for the first, column or ColorBy)``.

    Returns:
        ``{layer name: [columns]}``.

    Raises:
        ValueError: No layer to colour, or unknown layer or column.
    """
    out: Dict[str, List[str]] = {}
    for name, column in requests:
        if not layers:
            raise ValueError("colour columns need a layer")
        layer = layers[0] if name is None else _find(layers, name, "controls")
        scale = _scale(layer, column)
        out.setdefault(layer.name, [])
        if scale.column not in out[layer.name]:
            out[layer.name].append(scale.column)
    return out


def is_fixed_color(value: Any) -> bool:
    """True for a hex colour ``#rrggbb`` given where a column is expected."""
    return isinstance(value, str) and re.fullmatch("#[0-9a-fA-F]{6}", value) is not None


def _view_color(view: str, layer: Layer, given: Any) -> str:
    """The column that colours a layer in a view, or its one colour."""
    if not is_fixed_color(given):
        return _scale(layer, given).column
    if isinstance(layer, Raster):
        raise ValueError(f"view {view!r}: the raster {layer.name!r} cannot take one colour")
    return given


def _view_state(view: Any, layers: Sequence[Layer]) -> Dict[str, Any]:
    """One view as the page reads it."""
    for name in [*(view.layers or ()), *(view.arrows or ()), *(view.rasters or ())]:
        _find(layers, name, f"view {view.name!r}")
    visible = [la.name for la in layers if la.visible] if view.layers is None else list(view.layers)
    for chosen, kind in ((view.arrows, Arrows), (view.rasters, Raster)):
        if chosen is not None:
            of_kind = {la.name for la in layers if isinstance(la, kind)}
            visible = [n for n in visible if n not in of_kind] + list(chosen)
    colors = view.color
    if colors is not None and not isinstance(colors, Mapping):
        colors = {layers[0].name: colors}
    colors = {name: _view_color(view.name, _find(layers, name, f"view {view.name!r}"), c) for name, c in (colors or {}).items()}
    popup = view.popup
    if popup is not None and not isinstance(popup, Mapping):
        popup = {layers[0].name: popup}
    for name, columns in (popup or {}).items():
        layer = _find(layers, name, f"view {view.name!r}")
        for column in columns:
            layer._check(column)
        layer.columns = list(dict.fromkeys([*layer.columns, *columns]))
    state: Dict[str, Any] = {"label": view.name, "visible": visible, "color": colors}
    if popup is not None:
        state["popup"] = {k: list(v) for k, v in popup.items()}
    if view.choices:
        state["choices"] = [{"title": str(title), "label": str(option)} for title, option in view.choices.items()]
    for key, value in (("threeD", view.three_d), ("basemap", view.basemap), ("info", view.info or None)):
        if value is not None:
            state[key] = value
    return state


def view_states(views: Sequence[Any], layers: Sequence[Layer]) -> List[Dict[str, Any]]:
    """The views as the page reads them; also keeps their columns in the layers.

    Args:
        views: :class:`fancymaps.View` objects.
        layers: Layers of the map.

    Returns:
        One state per view.
    """
    if views and not layers:
        raise ValueError("views need layers")
    if len({tuple(view.choices or ()) for view in views}) > 1:
        raise ValueError("the choices of all the views need the same titles, in the same order")
    chosen = [tuple(view.choices.values()) for view in views if view.choices]
    if len(set(chosen)) < len(chosen):
        raise ValueError("two views have the same choices")
    return [_view_state(view, layers) for view in views]


def build_controls(layers: Sequence[Layer], colors: Mapping[str, List[str]], views: List[Dict[str, Any]], basemap: str,
                   three_d: bool, terrain: Optional[float], hillshade: Union[bool, str] = False,
                   backgrounds: Optional[Mapping[str, tuple]] = None) -> Controls:
    """The controls: one shape per first layer, switches of the others, colour by, views, 3D, depth.

    Args:
        layers: Layers of the map.
        colors: Columns per layer of :func:`colour_choices`.
        views: States of :func:`view_states`.
        basemap: Basemap selected.
        three_d: Start in 3D.
        terrain: Terrain exaggeration, or None without terrain.
        hillshade: Offer the switch of the relief shading; ``"off"`` starts it unchecked.
        backgrounds: ``{key: (label, style)}`` offered besides the OpenFreeMap styles.

    Returns:
        The panel.
    """
    entries = [{"key": la.name, "label": la.name, "layers": layer_ids(la), "on": la.visible,
                **({"info": la.info} if la.info else {})} for la in layers]
    opacity = {}
    if layers and (isinstance(layers[0], Raster) or layers[0].opacity_given):
        opacity["opacity"] = layers[0].opacity   # the general slider starts where the layer is
        if isinstance(layers[0], Raster) and layers[0].opacity_slider:
            entries[0]["ownSlider"] = True
    extrude = [f"fm:{la.name}" for la in layers if isinstance(la, Buildings)]
    deep = any(la.deep for la in layers)
    first = layers[0].name if layers else None
    specs = [layers[0].scales[c].spec() for c in colors.get(first, ())]
    groups = []
    for layer in layers[1:]:
        columns = colors.get(layer.name)
        if not columns:
            continue
        own = layer.color.column if isinstance(layer.color, ColorBy) and layer.color.column in columns else columns[0]
        groups.append({"key": layer.name, "label": layer.name, "columns": columns, "color": own})
    start = None
    if extrude or deep or terrain is not None:
        start = {"extrude": extrude, "height": "_height", "on": three_d}
        if terrain is not None:
            start.update(terrain=TERRARIUM, exaggeration=terrain)
    basemaps = {key: BASEMAP_TEXTS[key] for key in BASEMAP_STYLES}
    basemaps.update({key: label for key, (label, _) in (backgrounds or {}).items()})
    panel = Controls(basemaps=basemaps, basemap=basemap, color_columns=specs, shapes=entries[:1],
                     overlays=entries[1:], three_d=start, **opacity)
    panel.color_groups, panel.views, panel.deep = groups, views, deep
    panel.hillshade = hillshade
    panel.raster_sliders = [{"key": la.name, "title": la.name, "value": la.opacity}
                            for la in layers if isinstance(la, Raster) and la.opacity_slider]
    return panel
