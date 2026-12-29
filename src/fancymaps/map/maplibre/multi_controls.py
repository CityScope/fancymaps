"""The HTML and scripts of the layer switcher, the basemap controls and the style controls of a multi map."""
from __future__ import annotations

import json
from typing import Any, Dict, List, Optional, TYPE_CHECKING, Tuple, Union

from ...basemap.maplibre import BASEMAP_LABELS, BASEMAP_STYLES, _client_basemap_js
from ...templates import _js_template

if TYPE_CHECKING:
    from ...map.hierarchy import MultiHierarchyMap

# small per-group icons, matched by a substring of the group name
_GROUP_ICONS = [
    ("hex", "⬡"),  # ⬡ hexagon
    ("circ", "●"),  # ● circle
    ("census", "▦"),  # ▦ tiled square (census/GEOID polygons)
    ("street", "\U0001f6e3️"),  # 🛣️ road
    ("develop", "\U0001f3d7️"),  # 🏗️ construction/development overlay
]


def _group_icon(group_name: str) -> str:
    """The mnemonic icon of a group."""
    lower = group_name.lower()
    for key, icon in _GROUP_ICONS:
        if key in lower:
            return icon
    return "□"  # generic fallback


def switcher_html(
    multi: "MultiHierarchyMap", special_group_levels: Optional[List[str]], special_group_level_labels: Optional[Dict[str, str]]
) -> Tuple[str, str, str]:
    """The radios of the named groups, the dropdown of the hand-picked levels and the overlay checkboxes.

    Args:
        multi: The multi map.
        special_group_levels: Hand-picked levels, if any.
        special_group_level_labels: ``{level: text}`` of that dropdown.

    Returns:
        ``(radios, dropdown, checkboxes)`` as HTML.
    """
    named_radio_html = "\n".join(
        f'<label><input type="radio" name="__base_group" value="{g}"'
        f'{" checked" if g == multi.default else ""}> {_group_icon(g)} {g}</label><br>'
        for g in multi.named_hierarchy_maps
    )
    # 2026-09-01 (explicit user request: "an option to select none so no
    # hexagons no circles and no census just nothing"): an extra radio with
    # no matching key in `namedGroupLayers` -- the change handler below
    # already does `setGroupVisible(namedGroupLayers[g], g === el.value)`
    # for every real group, so `el.value === 'none'` alone (true for no
    # real group) hides all of them with no special-case JS needed.
    named_radio_html += '\n<label><input type="radio" name="__base_group" value="none"> □ None</label><br>'
    # Manual per-level picker for `special_group_levels` -- only meaningful
    # (and only shown, via the JS below) while `special_group_name` is the
    # active named group.
    special_level_select_html = ""
    if special_group_levels:
        _special_labels = special_group_level_labels or {}
        special_options = "\n".join(
            f'<option value="{lvl}">{_special_labels.get(lvl, lvl)}</option>'
            for lvl in special_group_levels
        )
        special_level_select_html = f"""
<div id="specialLevelRow" style="display:none;margin-top:4px;">
  <select id="specialLevelSelect" style="width:100%;">
    {special_options}
  </select>
</div>
"""
    overlay_checkbox_html = "\n".join(
        f'<label><input type="checkbox" name="__overlay_group" value="{g}"'
        f'{" checked" if multi.overlay_show.get(g, True) else ""}> {_group_icon(g)} {g}</label><br>'
        for g in multi.overlay_hierarchy_maps
    )
    return named_radio_html, special_level_select_html, overlay_checkbox_html


def basemap_controls(basemap: Union[str, Dict[str, Any]], all_layers: List[Dict[str, Any]]) -> Tuple[str, str]:
    """The basemap chooser, its opacity and black-and-white controls.

    Args:
        basemap: Name or spec of the first basemap.
        all_layers: Layers of the style; the basemap goes below the first.

    Returns:
        ``(html, script)``.
    """
    _first_overlay_layer_id = all_layers[0]["id"] if all_layers else None
    basemap_options_html = "\n".join(
        f'<option value="{key}"{" selected" if key == basemap else ""}>{BASEMAP_LABELS.get(key, key)}</option>'
        for key in BASEMAP_STYLES
    )
    basemap_controls_html = f"""
    <hr>
    <div style="margin-top:4px;">
      <label style="display:block;">Basemap<br>
        <select id="basemapSelect" style="width:100%;">{basemap_options_html}</select>
      </label>
      <label style="display:block;margin-top:6px;">Basemap opacity <span id="basemapOpacityValue">100%</span><br>
        <input type="range" id="basemapOpacitySlider" min="0" max="100" value="100" style="width:100%;">
      </label>
      <label style="display:block;margin-top:4px;">
        <input type="checkbox" id="basemapBwCheckbox"> Black &amp; white basemap
        <span style="color:#888;">(raster basemaps only)</span>
      </label>
    </div>
"""
    if isinstance(basemap, str):
        _initial_basemap_key = basemap
        _basemap_styles_for_js = BASEMAP_STYLES
    else:
        _initial_basemap_key = "__initial"
        _bm_custom = dict(basemap)
        if "type" not in _bm_custom:
            _bm_custom["type"] = "raster" if "tiles" in _bm_custom else "vector-style"
        _basemap_styles_for_js = {**BASEMAP_STYLES, "__initial": _bm_custom}
    basemap_controls_js = _client_basemap_js(
        _basemap_styles_for_js,
        _initial_basemap_key,
        json.dumps(_first_overlay_layer_id),
        with_controls=True,
    )
    return basemap_controls_html, basemap_controls_js


def style_controls(
    groups: Any,
    radius_field_domains: Optional[Dict[str, tuple]],
    opacity_field_domains: Optional[Dict[str, tuple]],
    circle_fields: Optional[List[str]],
    opacity_fields: Optional[List[str]],
    default_circle_field: Optional[str],
    field_labels: Optional[Dict[str, str]],
    radius_field_domains_by_res: Optional[Dict[int, Dict[str, tuple]]],
    circle_zoom_bands: Optional[Dict[int, tuple]],
) -> Tuple[str, str]:
    """"Circle size by", opacity and contrast controls (arguments as in ``save_multi_maplibre``).

    Returns:
        ``(html, script)``.
    """
    shape_layer_id_types = groups.shape_layer_types()
    circle_layer_ids = groups.circle_layers()
    circle_fields = circle_fields or []
    opacity_fields = opacity_fields or []
    radius_field_domains = radius_field_domains or {}
    opacity_field_domains = opacity_field_domains or {}
    field_labels = field_labels or {}
    circle_field_options_html = "\n".join(
        f'<option value="{f}"{" selected" if f == default_circle_field else ""}>{field_labels.get(f, f)}</option>'
        for f in circle_fields
        if f in radius_field_domains
    )
    opacity_field_options_html = "\n".join(
        f'<option value="{f}">{field_labels.get(f, f)}</option>'
        for f in opacity_fields
        if f in opacity_field_domains
    )
    style_controls_html = f"""
    <hr>
    <div style="margin-top:4px;">
      {"<div id='circleSizeByRow'><label style='display:block;'>Circle size by<br><select id='circleFieldSelect' style='width:100%;'>" + circle_field_options_html + "</select></label></div>" if circle_field_options_html else ""}
      <label id="circleScaleRow" style="display:block;margin-top:6px;">Circle size <span id="circleScaleValue">100%</span><br>
        <input type="range" id="circleScaleSlider" min="30" max="300" value="100" style="width:100%;">
      </label>
      <label style="display:block;margin-top:6px;">Hex/circle/census opacity <span id="shapeOpacityValue">75%</span><br>
        <input type="range" id="shapeOpacitySlider" min="0" max="100" value="75" style="width:100%;">
      </label>
      <label style="display:block;margin-top:6px;">Opacity by<br>
        <select id="opacitySelect" style="width:100%;">
          <option value="none">None (fixed)</option>
          {opacity_field_options_html}
        </select>
      </label>
      <label style="display:block;margin-top:6px;">Contrast <span id="opacityContrastValue">50%</span><br>
        <input type="range" id="opacityContrastSlider" min="0" max="200" value="50" style="width:100%;">
      </label>
    </div>
"""
    radius_field_domains_by_res = radius_field_domains_by_res or {}
    circle_zoom_bands = circle_zoom_bands or {}
    style_controls_js = _js_template("save_multi_maplibre_style_controls_js.js", [json.dumps({k: list(v) for k, v in radius_field_domains.items()}), json.dumps({str(res): {k: list(v) for k, v in d.items()} for res, d in radius_field_domains_by_res.items()}), json.dumps({str(res): list(band) for res, band in circle_zoom_bands.items()}), json.dumps({k: list(v) for k, v in opacity_field_domains.items()}), json.dumps(shape_layer_id_types), json.dumps(circle_layer_ids), json.dumps(default_circle_field)])
    return style_controls_html, style_controls_js
