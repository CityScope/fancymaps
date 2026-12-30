"""``save_multi_maplibre``: several hierarchies in one page."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, TYPE_CHECKING, Tuple, Union

from ..popup import with_popup_script
from ...basemap.maplibre import (
    BASEMAP_STYLES,  # noqa: F401
    DEFAULT_BASEMAP,
    MAPLIBRE_CDN,
    MAPLIBRE_CSS_CDN,
    PMTILES_CDN,
    _TOPLEFT_CONTROLS_JS,
    _custom_select_js,
)
from ...panels.shared import page_script
from ...templates import _js_file, _js_template
from .hierarchy_map import LIVE_LAYERS_JS
from .multi_controls import basemap_controls, style_controls, switcher_html
from .multi_groups import Groups
from .zoom import _bbox_fit_zoom

if TYPE_CHECKING:
    from ...map.hierarchy import MultiHierarchyMap


#: a plugin of the page: returns the HTML placed after the map and the script run last
PageExtension = Callable[[], Tuple[str, str]]


def _initial_view(multi: "MultiHierarchyMap") -> tuple:
    """Centre and zooms of the page: the middle of the first group, the zoom that fits the default one."""
    first = next(iter(multi.named_hierarchy_maps.values()))
    bounds = first.hierarchy.level_bounds(first.levels[0])
    center = [(bounds[0] + bounds[2]) / 2, (bounds[1] + bounds[3]) / 2]
    # The DEFAULT group (not necessarily `first`, which is just whichever
    # group was added first) decides the initial zoom, since that's the
    # group actually visible on load -- census when available (coarsest
    # level = simplest choropleth, fastest to load), else hexagons.
    default_hmap = multi.named_hierarchy_maps.get(multi.default, first)
    default_bounds = default_hmap.hierarchy.level_bounds(default_hmap.levels[0])
    # 2026-09-06, explicit user request -- see `_bbox_fit_zoom`'s docstring
    # and the matching comment at the single-group call site above.
    initial_zoom = _bbox_fit_zoom(default_bounds)
    overview_exit_zoom = _bbox_fit_zoom(default_bounds, pad_factor=8.0)
    return center, initial_zoom, overview_exit_zoom


def _switcher_script(multi: "MultiHierarchyMap", groups: Groups, name: str, levels: Optional[List[str]], fallback: Optional[str], fallback_zoom: int) -> str:
    """The script of the layer switcher, with the circle symbols."""
    group_layer_ids = groups.group_layer_ids
    group_level_layer_ids = groups.group_level_layer_ids
    circle_symbol_paint = groups.circle_symbol_paint
    special_group_name, special_group_levels = name, levels
    special_group_fallback_level, special_group_fallback_zoom = fallback, fallback_zoom
    switcher_js = _js_template("save_multi_maplibre_switcher_js.js", [json.dumps({g: ids for g, ids in group_layer_ids.items() if g in multi.named_hierarchy_maps}), json.dumps({g: ids for g, ids in group_layer_ids.items() if g in multi.overlay_hierarchy_maps}), json.dumps({lvl: group_level_layer_ids.get(f'{special_group_name}:{lvl}', []) for lvl in special_group_levels or []}), json.dumps(special_group_name), json.dumps(special_group_fallback_level), int(special_group_fallback_zoom)])
    switcher_js = _js_template("circle_symbols_js.js", [json.dumps(circle_symbol_paint)]) + "\n" + switcher_js
    return switcher_js


def save_multi_maplibre(
    multi: "MultiHierarchyMap",
    path: str,
    basemap: Union[str, Dict[str, Any]] = DEFAULT_BASEMAP,
    title: str = "Map",
    radius_field_domains: Optional[Dict[str, tuple]] = None,
    opacity_field_domains: Optional[Dict[str, tuple]] = None,
    circle_fields: Optional[List[str]] = None,
    opacity_fields: Optional[List[str]] = None,
    default_circle_field: Optional[str] = None,
    field_labels: Optional[Dict[str, str]] = None,
    radius_field_domains_by_res: Optional[Dict[int, Dict[str, tuple]]] = None,
    circle_zoom_bands: Optional[Dict[int, tuple]] = None,
    special_group_levels: Optional[List[str]] = None,
    special_group_level_labels: Optional[Dict[str, str]] = None,
    special_group_name: str = "special",
    special_group_fallback_level: Optional[str] = None,
    special_group_fallback_zoom: int = 5,
    extensions: Sequence[PageExtension] = (),
) -> str:
    """Render a :class:`~fancymaps.map.hierarchy.MultiHierarchyMap` via MapLibre.

    Layer ids are ``{group}:{level}_{type}``. Named groups are radio buttons, overlays checkboxes. Levels of ``special_group_levels``
    are not zoom banded: one is picked in a dropdown.

    Args:
        multi: A built :class:`~fancymaps.map.hierarchy.MultiHierarchyMap`.
        path: HTML file to write.
        basemap: Basemap name or spec.
        title: Page title.
        radius_field_domains: ``{field: (min, max)}`` for the "Circle size by" control.
        opacity_field_domains: ``{field: (min, max)}`` for the "Opacity by" control.
        circle_fields: Fields offered in "Circle size by".
        opacity_fields: Fields offered in "Opacity by".
        default_circle_field: Field selected first in "Circle size by".
        field_labels: ``{field: display text}`` for those dropdowns (default: the column name).
        radius_field_domains_by_res: ``{H3 resolution: {field: (min, max)}}``: per-resolution circle domains.
        circle_zoom_bands: ``{H3 resolution: (min zoom, max zoom)}``; picks the legend domain at the current zoom.
        special_group_levels: Levels of the special group shown one at a time.
        special_group_level_labels: ``{level: display text}`` for the special-level dropdown.
        special_group_name: Name of the special group.
        special_group_fallback_level: Special level shown below ``special_group_fallback_zoom`` while another is picked.
        special_group_fallback_zoom: Zoom below which the fallback level is shown.
        extensions: Page plugins; each returns ``(html, script)``.

    Returns:
        The written path.
    """
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    groups = Groups(out.parent)
    for group_name, hmap in multi.named_hierarchy_maps.items():
        groups.add(group_name, hmap, visible=(group_name == multi.default))
    for group_name, hmap in multi.overlay_hierarchy_maps.items():
        groups.add(group_name, hmap, visible=multi.overlay_show.get(group_name, True))
    groups.hide_special(special_group_name, special_group_levels)

    # The basemap is added by the page itself after the map exists (a vector style cannot be part of this style object).
    center, initial_zoom, overview_exit_zoom = _initial_view(multi)
    style_obj = {"version": 8, "sources": groups.all_sources, "layers": groups.all_layers}
    popup_lookup_js = "{\n" + ",\n".join(groups.popup_lookup_entries) + "\n}"
    named_radio_html, special_level_select_html, overlay_checkbox_html = switcher_html(
        multi, special_group_levels, special_group_level_labels)
    basemap_controls_html, basemap_controls_js = basemap_controls(basemap, groups.all_layers)
    style_controls_html, style_controls_js = style_controls(
        groups, radius_field_domains, opacity_field_domains, circle_fields, opacity_fields, default_circle_field,
        field_labels, radius_field_domains_by_res, circle_zoom_bands)
    switcher_js = _switcher_script(multi, groups, special_group_name, special_group_levels,
                                   special_group_fallback_level, special_group_fallback_zoom)
    # live recolour hook: sources are named "{group}:{level}", which callers pass as ``level``
    recolor_js = _js_template("save_multi_maplibre_recolor_js.js", [json.dumps(groups.recolorable_sources()), json.dumps(groups.score_interpolators)])
    interaction_js = _js_template("save_multi_maplibre_interaction_js.js", [recolor_js, popup_lookup_js, json.dumps(groups.interactive_layer_ids), LIVE_LAYERS_JS])
    parts = [extension() for extension in extensions]
    extra_html = "\n".join(html for html, _ in parts)
    extra_js = "\n".join(script for _, script in parts)

    html = _js_template("save_multi_maplibre_html.html", [title, MAPLIBRE_CSS_CDN, MAPLIBRE_CDN, PMTILES_CDN, _custom_select_js(), named_radio_html, special_level_select_html, style_controls_html, '<hr>' + overlay_checkbox_html if overlay_checkbox_html else '', basemap_controls_html, extra_html, json.dumps(style_obj), json.dumps(center), initial_zoom, overview_exit_zoom, _TOPLEFT_CONTROLS_JS, switcher_js, basemap_controls_js, style_controls_js, interaction_js, extra_js])
    html = html.replace("/*__PAGE__*/", page_script())
    html = html.replace("/*__LAYER_PANEL__*/", _js_file("layer_panel_js.js"))   # the legend arrows and the page buttons (one source: also injected into pages built earlier)
    out.write_text(with_popup_script(html), encoding="utf-8")
    return str(out)
