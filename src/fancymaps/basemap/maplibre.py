"""Basemap styles and the client-side basemap switcher."""
from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

from ..templates import (
    _js_file,
    _js_template,
)




MAPLIBRE_CDN = "https://unpkg.com/maplibre-gl@5.13.0/dist/maplibre-gl.js"
MAPLIBRE_CSS_CDN = "https://unpkg.com/maplibre-gl@5.13.0/dist/maplibre-gl.css"
PMTILES_CDN = "https://unpkg.com/pmtiles@4.5.0/dist/pmtiles.js"

# Background maps: OpenFreeMap vector styles (`openfreemap_*` -- no API key, no
# signup, OSM-based, MapLibre-native) plus a few raster options
# (`openstreetmap`, `esri_imagery`, Google).
#
# Two distinct shapes live in this dict, both tagged with an explicit
# "type":
#   - "raster": the original shape -- a raster XYZ `tiles` URL template
#     list + `attribution`, swapped in as a single `type: 'raster'`
#     source/layer pair (see `_client_basemap_js` below).
#   - "vector-style": an OpenFreeMap-style full MapLibre style document,
#     identified only by its `url` (fetched client-side at basemap-switch
#     time -- see `_client_basemap_js`'s docstring for why this isn't
#     fetched at build time) + a manually-supplied `attribution` (OpenFreeMap
#     style JSON does not embed a `sources[...].attribution` field the way
#     CARTO/OSM raster tiles do, so this is hardcoded to OpenFreeMap's
#     requested attribution text instead of being read out of the style).
BASEMAP_STYLES = {
    "openfreemap_positron": {
        "type": "vector-style",
        "url": "https://tiles.openfreemap.org/styles/positron",
        "attribution": (
            '&copy; <a href="https://openfreemap.org">OpenFreeMap</a> '
            '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
        ),
    },
    "openfreemap_bright": {
        "type": "vector-style",
        "url": "https://tiles.openfreemap.org/styles/bright",
        "attribution": (
            '&copy; <a href="https://openfreemap.org">OpenFreeMap</a> '
            '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
        ),
    },
    "openfreemap_liberty": {
        "type": "vector-style",
        "url": "https://tiles.openfreemap.org/styles/liberty",
        "attribution": (
            '&copy; <a href="https://openfreemap.org">OpenFreeMap</a> '
            '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
        ),
    },
    "openfreemap_dark": {
        "type": "vector-style",
        "url": "https://tiles.openfreemap.org/styles/dark",
        "attribution": (
            '&copy; <a href="https://openfreemap.org">OpenFreeMap</a> '
            '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
        ),
    },
    "openstreetmap": {
        "type": "raster",
        "tiles": [
            "https://a.tile.openstreetmap.org/{z}/{x}/{y}.png",
            "https://b.tile.openstreetmap.org/{z}/{x}/{y}.png",
            "https://c.tile.openstreetmap.org/{z}/{x}/{y}.png",
        ],
        "attribution": "&copy; OpenStreetMap contributors",
    },
    "esri_imagery": {
        "type": "raster",
        "tiles": [
            "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"
        ],
        "attribution": "Esri, Maxar, Earthstar Geographics",
    },
    "google_roadmap": {
        "type": "raster",
        "tiles": [
            f"https://mt{i}.google.com/vt/lyrs=m&x={{x}}&y={{y}}&z={{z}}"
            for i in range(4)
        ],
        "attribution": "&copy; Google",
    },
    "google_satellite": {
        "type": "raster",
        "tiles": [
            f"https://mt{i}.google.com/vt/lyrs=s&x={{x}}&y={{y}}&z={{z}}"
            for i in range(4)
        ],
        "attribution": "&copy; Google",
    },
    "google_hybrid": {
        "type": "raster",
        "tiles": [
            f"https://mt{i}.google.com/vt/lyrs=y&x={{x}}&y={{y}}&z={{z}}"
            for i in range(4)
        ],
        "attribution": "&copy; Google",
    },
}

# Default basemap: OpenFreeMap Positron (light, minimal look).
DEFAULT_BASEMAP = "openfreemap_positron"

# Labels shown in the basemap-switcher dropdown.
BASEMAP_LABELS = {
    "openfreemap_positron": "OpenFreeMap Positron (light)",
    "openfreemap_bright": "OpenFreeMap Bright",
    "openfreemap_liberty": "OpenFreeMap Liberty",
    "openfreemap_dark": "OpenFreeMap Dark",
    "openstreetmap": "OpenStreetMap",
    "esri_imagery": "Esri World Imagery (satellite)",
    "google_roadmap": "Google Maps",
    "google_satellite": "Google Satellite",
    "google_hybrid": "Google Hybrid",
}

def _extract_score_interpolator(
    color_expr: Any,
) -> Optional[tuple[str, List[List[Any]]]]:
    """``(column, [[value, colour], ...])`` of an ``interpolate`` colour expression, else None.

    Also reads the ``case`` wrapper of ``ColorSpec`` and a ``coalesce`` around ``get``; lets the page colour recomputed values.
    """
    interp = color_expr
    if (
        isinstance(color_expr, list)
        and len(color_expr) == 4
        and color_expr[0] == "case"
    ):
        interp = color_expr[2]
    if not (
        isinstance(interp, list) and len(interp) >= 4 and interp[0] == "interpolate"
    ):
        return None
    get_expr = interp[2]
    if isinstance(get_expr, list) and len(get_expr) == 3 and get_expr[0] == "coalesce":
        get_expr = get_expr[1]
    if not (isinstance(get_expr, list) and len(get_expr) == 2 and get_expr[0] == "get"):
        return None
    column = get_expr[1]
    pairs = interp[3:]
    stops = [[pairs[i], pairs[i + 1]] for i in range(0, len(pairs) - 1, 2)]
    if not stops:
        return None
    return column, stops


def _client_basemap_js(
    basemap_styles: Dict[str, Any],
    initial_key: str,
    before_id_json: str,
    with_controls: bool,
) -> str:
    """Page script that adds and swaps the basemap, raster or vector style.

    A vector style is fetched by the page, never at build time; its ids are prefixed ``__bm_`` and it goes below the data.
    With ``with_controls``, opacity is set per layer type and black-and-white is off for vector styles.
    """
    js = _js_template("client_basemap_js_js.js", [json.dumps(basemap_styles), before_id_json, json.dumps(initial_key)])
    if with_controls:
        js += """
    document.getElementById('basemapSelect').addEventListener('change', function(e) {
      __applyBasemap(e.target.value);
    });
    document.getElementById('basemapOpacitySlider').addEventListener('input', function(e) {
      const pct = parseInt(e.target.value, 10);
      document.getElementById('basemapOpacityValue').textContent = pct + '%';
      __bmApplyOpacityBw();
    });
    document.getElementById('basemapBwCheckbox').addEventListener('change', function(e) {
      __bmApplyOpacityBw();
    });
"""
    return js


# Top-left control row (zoom +/-, north arrow, and -- when a page injects one -- the language switch) plus the compact OSM attribution.
# Shared by both map templates; plain string (not an f-string), interpolated verbatim.
_TOPLEFT_CONTROLS_JS = r"""
    (function() {
      var st = document.createElement('style');
      st.textContent =
        '.maplibregl-ctrl-top-left{display:flex;flex-direction:row;align-items:flex-start;margin-left:var(--tl-left,0px);z-index:10003}' +
        '.maplibregl-ctrl-top-left .maplibregl-ctrl-group{display:flex;flex-direction:row}' +
        '.maplibregl-ctrl-top-left .maplibregl-ctrl-group button+button{border-top:0;border-left:1px solid #ddd}' +
        '#lang-switch{position:fixed!important;top:10px!important;right:auto!important;left:calc(var(--tl-left,0px) + 106px)!important;opacity:.9!important;' +
        'background:rgba(255,255,255,.92);border-radius:4px;padding:6px 7px;box-shadow:0 0 0 2px rgba(0,0,0,.1)}';
      document.head.appendChild(st);
      map.addControl(new maplibregl.NavigationControl({visualizePitch: false}), 'top-left');
      map.addControl(new maplibregl.AttributionControl({compact: true}), 'bottom-right');
      // Collapsed by default: MapLibre opens a compact control the first time it fills it, so keep closing it until the user
      // clicks the (i) button; after that the control behaves normally (click to expand / collapse).
      var attribTouched = false;
      document.addEventListener('mousedown', function(e) { if (e.target.closest && e.target.closest('.maplibregl-ctrl-attrib-button')) attribTouched = true; }, true);
      document.addEventListener('touchstart', function(e) { if (e.target.closest && e.target.closest('.maplibregl-ctrl-attrib-button')) attribTouched = true; }, true);
      function collapseAttrib() {
        document.querySelectorAll('.maplibregl-ctrl-attrib').forEach(function(a) {
          if (!a.dataset.tlInit) {
            a.dataset.tlInit = '1';
            new MutationObserver(function() { if (attribTouched) return; if (a.hasAttribute('open')) a.removeAttribute('open'); if (a.classList.contains('maplibregl-compact-show')) a.classList.remove('maplibregl-compact-show'); })
              .observe(a, {attributes: true, attributeFilter: ['open', 'class']});
          }
          if (!attribTouched) { if (a.hasAttribute('open')) a.removeAttribute('open'); if (a.classList.contains('maplibregl-compact-show')) a.classList.remove('maplibregl-compact-show'); }
        });
      }
      collapseAttrib(); map.once('load', collapseAttrib); map.on('idle', collapseAttrib); setTimeout(collapseAttrib, 800);
      // Sit to the right of the "Draw a new line" button when the page has one (it is hidden at low zoom).
      function place() {
        var b = document.getElementById('routeEditToggleBtn'), left = 0;
        if (b && b.offsetParent !== null) left = Math.round(b.getBoundingClientRect().right);
        document.documentElement.style.setProperty('--tl-left', left + 'px');
      }
      place(); setInterval(place, 600);
      // Development overlay: only active (and only loaded) at high zoom; below it the layer is outside its zoom range, so
      // MapLibre neither renders it nor requests its tiles even when the checkbox is on.
      window.__devMinZoom = window.__devMinZoom || 9;
      function devZoom() {
        try {
          map.getStyle().layers.forEach(function(l) {
            if (/development/.test(l.id) && map.getLayer(l.id)) map.setLayerZoomRange(l.id, window.__devMinZoom, 24);
          });
        } catch (e) {}
      }
      if (map.isStyleLoaded()) devZoom(); else map.once('load', devZoom);
    })();
"""


def _custom_select_js() -> str:
    """Script replacing every ``<select>`` (also ones added later) by a dropdown that closes only on a choice or an outside click; ``.value`` keeps working."""
    return _js_file("custom_select_js.js")
