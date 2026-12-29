"""Per-level options of a hierarchy map and the deepest tiled zoom."""
from __future__ import annotations

import json
import os
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from ..style.colors import ColorSpec

# Actually generating .pbf tiles all the way out to zoom 25 is intractable
# (tile counts grow as 4^z): like a raster basemap, each level's vector
# tiles are only ever generated up to a practical native zoom, and Leaflet
# reuses/upscales the deepest generated tile for anything beyond that,
# exactly like TileLayer's max_native_zoom/max_zoom split in basemap.py.
#
# **Raised from 14 to 18 (2026-08-12), at the user's explicit request**: 14
# (~10 m/px) was originally chosen as "finer than any of this package's
# geometries need," but that assumption doesn't hold once you can zoom a
# street-edges layer in past building scale -- at z14, a single tile pixel
# spans ~10 real meters, so upscaled overzoom rendering of narrow street
# geometry looks visibly blocky/pixelated exactly as reported. 18 (~0.6
# m/px) is sub-meter precision, well past visible pixelation for street-
# level data, at the cost of slower tile generation (tile count grows as
# 4^z, so z18 generates roughly 4^4 = 256x the tiles of z14 for any level
# whose zoom range actually reaches that deep -- multiple extra minutes of
# `build()` time is the explicit tradeoff being made here for visual
# quality). Levels whose own zoom range tops out below 18 are unaffected
# (this is a ceiling, not a floor -- see `min(max_z, MAX_NATIVE_TILE_ZOOM)`
# below).
# Overridable (e.g. continent-scale maps set 14: MapLibre overzooms past it) via
# the FANCYMAPS_MAX_NATIVE_TILE_ZOOM environment variable.
MAX_NATIVE_TILE_ZOOM = int(os.environ.get("FANCYMAPS_MAX_NATIVE_TILE_ZOOM", "16"))


@dataclass
class MapLayer:
    """Per-level rendering configuration for one hierarchy level.

    Attributes:
        style: A :class:`ColorSpec` describing color/fill declaratively.
        style_js: Leaflet style function; wins over ``style``.
        popup_fields: Attribute columns to show in a default popup table.
        popup_js: Raw JS function ``function(properties){ return '<html>'; }`` building the popup content, bypassing ``popup_fields``.
        tooltip_js: Raw JS function building tooltip content, analogous to ``popup_js``.
        legend_html: Raw HTML overriding the auto-generated legend box for this level.
        resolution: Explicit ``(min_zoom, max_zoom)`` override for this level, bypassing auto-assignment.
        buffer_frac: Tile buffer as a fraction of tile width, forwarded to :func:`~fancymaps.tiles.levels.write_level_tiles` (default 2%); circle layers need more so circles are not cut at tile edges.
        layer_type: Key of :mod:`fancymaps.layers`, default ``polygon``; read by the MapLibre renderer.
        feature_filter: MapLibre filter expression of the features drawn, e.g. ``["has", "population"]``; None: all.
        native_zoom_range: Zooms actually tiled, when fewer than shown (tiles are reused beyond); only for layers that look alike at all zooms.
    """

    style: Optional[ColorSpec] = None
    style_js: Optional[str] = None
    popup_fields: Optional[List[str]] = None
    popup_js: Optional[str] = None
    tooltip_js: Optional[str] = None
    legend_html: Optional[str] = None
    resolution: Optional[Any] = None
    buffer_frac: Optional[float] = None
    native_zoom_range: Optional[Any] = None
    layer_type: Optional[str] = None
    feature_filter: Optional[List[Any]] = None
    maplibre_paint: Optional[Dict[str, Any]] = None
    """Raw MapLibre GL `paint` dict, used verbatim by
    :class:`fancymaps.map.maplibre.MapLibreHierarchyMap` in place
    of translating ``style``/``style_js`` (which is Leaflet/Folium-specific
    JS and has no MapLibre equivalent). Takes precedence over ``style``.
    Callers whose per-level coloring is expressed as ``style_js`` (a raw JS
    function -- e.g. `transitlos.map.build`'s score-based red/yellow/green
    ramp) must additionally set this to get the equivalent MapLibre
    ``["interpolate", ...]``/``["step", ...]`` paint expression; MapLibre
    output otherwise falls back to a flat default fill color for that
    level."""


def _default_style_js(level_name: str) -> str:
    """Leaflet style function of a level without one."""
    return (
        "function(properties) {\n"
        "  return {color: '#3388ff', weight: 1, fill: true, "
        "fillColor: '#3388ff', fillOpacity: 0.4};\n"
        "}"
    )


def _popup_js_from_fields(fields: List[str]) -> str:
    """Popup function showing the fields."""
    fields_json = json.dumps(fields)
    return (
        "function(properties) {\n"
        f"  var fields = {fields_json};\n"
        "  var html = '<table>';\n"
        "  fields.forEach(function(f) {\n"
        "    html += '<tr><td style=\"font-weight:600;padding-right:6px;\">' + f + "
        "'</td><td>' + properties[f] + '</td></tr>';\n"
        "  });\n"
        "  html += '</table>';\n"
        "  return html;\n"
        "}"
    )
