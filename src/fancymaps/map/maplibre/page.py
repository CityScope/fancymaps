"""The HTML page of one hierarchy drawn with MapLibre: click popups, hover, live recolour."""
from __future__ import annotations

import json
from typing import Any, Dict, List

from ...basemap.maplibre import MAPLIBRE_CDN, MAPLIBRE_CSS_CDN, PMTILES_CDN, _TOPLEFT_CONTROLS_JS, _custom_select_js
from ...panels.shared import page_script
from ...templates import tile_source_js

# JS: the layers of `ids` that can hold a feature at a point right now -- visible, inside their zoom range and (chunked sources) whose bounds
# contain the point. queryRenderedFeatures over every layer of a nationwide page (thousands of chunk layers) costs 0.3-2 s per call; over
# these few, milliseconds. Used by hover, click and the pages' own centre lookups.
LIVE_LAYERS_JS = """window.__liveLayers = window.__liveLayers || function(m, ids, ll) {
      var z = m.getZoom(), out = [];
      if (ll && ll.wrap) ll = ll.wrap();
      for (var i = 0; i < ids.length; i++) {
        var L = m.getLayer(ids[i]); if (!L) continue;
        if (m.getLayoutProperty(ids[i], 'visibility') === 'none') continue;
        if (z < (L.minzoom || 0) || z >= (L.maxzoom == null ? 24 : L.maxzoom)) continue;
        if (ll) { var s = m.getSource(L.source), b = s && s.bounds; if (b && (ll.lng < b[0] || ll.lng > b[2] || ll.lat < b[1] || ll.lat > b[3])) continue; }
        out.push(ids[i]);
      }
      return out;
    };"""


def recolor_script(recolorable_source_ids: Dict[str, List[str]]) -> str:
    """The page functions that set and clear a colour override per feature.

    Args:
        recolorable_source_ids: ``{level: source ids}``.

    Returns:
        JavaScript.
    """
    recolor_js = f"""
    // Live recolor API (scenario editor / computeAccess() hook): set or
    // clear a per-feature color override via MapLibre feature-state, so a
    // recompute can repaint affected hexagons/geoids without touching
    // source data or rebuilding tiles. `level` is a hierarchy level name
    // (e.g. 'hexagons_r8', 'census_blockgroup'); `featureId` must match the
    // level's promoted id column (see `hierarchy.id_cols`). A chunked
    // level's feature lives in exactly one chunk source, but since we
    // don't know which one without a lookup, the override is applied to
    // every chunk source for that level -- harmless no-ops on sources that
    // don't have the feature loaded.
    window.__mapLevelSources = {json.dumps(recolorable_source_ids)};
    window.__hasMapLevel = function(level) {{
      return level in window.__mapLevelSources;
    }};
    window.__setAccessOverride = function(level, featureId, colorHex) {{
      if (!(level in window.__mapLevelSources)) return false;
      window.__mapLevelSources[level].forEach(function(srcId) {{
        map.setFeatureState({{source: srcId, sourceLayer: level, id: featureId}}, {{access_override: colorHex}});
      }});
      return true;
    }};
    window.__clearAccessOverride = function(level, featureId) {{
      if (!(level in window.__mapLevelSources)) return false;
      window.__mapLevelSources[level].forEach(function(srcId) {{
        map.removeFeatureState({{source: srcId, sourceLayer: level, id: featureId}}, 'access_override');
      }});
      return true;
    }};
    window.__clearAllAccessOverrides = function(level) {{
      if (!(level in window.__mapLevelSources)) return;
      window.__mapLevelSources[level].forEach(function(srcId) {{
        map.removeFeatureState({{source: srcId, sourceLayer: level}}, 'access_override');
      }});
    }};
"""
    return recolor_js


def interaction_script(recolor_js: str, popup_lookup_js: str, interactive_layer_ids: List[str]) -> str:
    """Click popups and hover of the page.

    Args:
        recolor_js: Script of :func:`recolor_script`.
        popup_lookup_js: JavaScript object ``{layer id: popup function}``.
        interactive_layer_ids: Layers that react.

    Returns:
        JavaScript.
    """
    interaction_js = f"""
    {recolor_js}
    const popupFns = {popup_lookup_js};
    const interactiveLayerIds = {json.dumps(interactive_layer_ids)};
    {LIVE_LAYERS_JS}
    // `maxWidth` explicit (2026-09-01, live user report): MapLibre's own
    // default (240px) was clamping this popup well below the 480px the
    // shape popup's own inner content (`_shape_popup_js` in transitLOS,
    // widened for exactly this table) already asks for -- the click popup
    // for hexagons/circles/census shapes was cramped regardless of the
    // inner CSS. 600px leaves margin around the 560px content.
    const popup = new maplibregl.Popup({{closeButton: true, closeOnClick: true, maxWidth: '600px'}});

    map.on('click', function(e) {{
      // Bug fix (user report): clicking a stop marker must never ALSO pop
      // open this shape (hex/circle/census) popup underneath it. MapLibre
      // dispatches every registered 'click' listener for a click
      // regardless of layer order or `preventDefault`/`stopPropagation`
      // (see `Evented.fire` -- it loops every listener unconditionally),
      // so a plain ordering/`stopPropagation` fix can't work here across
      // this module and whatever else (e.g. transitlos.map.build's stop
      // markers) also registers its own 'click' listener on the same
      // `map`. Instead, callers that own a higher-priority point layer
      // (stop markers, drawn-route vertices, ...) publish their layer ids
      // on `window.__mapClickPriorityLayers`; checked here, at click time,
      // so it works regardless of which module's JS happens to load/run
      // first.
      // Bug fix (user report): the route-draw editor's own click handler
      // (`_route_draw_html_js`) must take priority over this popup while
      // it's actively adding/moving/deleting a stop or node -- otherwise
      // clicking a hexagon/census polygon (or an existing stop) to place
      // an edit also popped this info popup open underneath the editor.
      if (window.__routeEditorMode && window.__routeEditorMode !== 'idle') return;
      const priorityLayers = (window.__mapClickPriorityLayers || []).filter((id) => map.getLayer(id));
      if (priorityLayers.length && map.queryRenderedFeatures(e.point, {{layers: priorityLayers}}).length) {{
        return;
      }}
      // No cell/hexagon popups at very low zoom (e.g. the whole-country view): cells are sub-pixel there.
      if (map.getZoom() < (window.__minCellPopupZoom != null ? window.__minCellPopupZoom : 6)) return;
      const features = (function(ls) {{ return ls.length ? map.queryRenderedFeatures(e.point, {{layers: ls}}) : []; }})(window.__liveLayers(map, interactiveLayerIds, e.lngLat));
      if (!features.length) return;
      const f = features[0];
      // A page can take over the click popup (transitlos: always the H3 res-7 cell under the point, with percentiles).
      if (window.__openCellPopup && window.__openCellPopup(e.lngLat.lng, e.lngLat.lat, {{feature: f}})) return;
      const fn = popupFns[f.layer.id];
      const html = fn ? fn(f.properties) : JSON.stringify(f.properties);
      popup.setLngLat(e.lngLat).setHTML(html).addTo(map);
    }});

    let hoveredId = null;
    let hoveredLayer = null;
    map.on('mousemove', function(e) {{
      if (!map.isStyleLoaded()) return;
      const features = (function(ls) {{ return ls.length ? map.queryRenderedFeatures(e.point, {{layers: ls}}) : []; }})(window.__liveLayers(map, interactiveLayerIds, e.lngLat));
      map.getCanvas().style.cursor = features.length ? 'pointer' : '';
      if (hoveredId !== null && hoveredLayer) {{
        map.setFeatureState({{source: hoveredLayer, id: hoveredId}}, {{hover: false}});
      }}
      if (features.length) {{
        hoveredLayer = features[0].source;
        hoveredId = features[0].id;
        if (hoveredId !== undefined && hoveredId !== null) {{
          map.setFeatureState({{source: hoveredLayer, id: hoveredId}}, {{hover: true}});
        }}
      }} else {{
        hoveredId = null;
        hoveredLayer = null;
      }}
    }});
"""
    return interaction_js


def page_html(
    title: str,
    style_obj: Dict[str, Any],
    center: List[float],
    initial_zoom: Any,
    overview_exit_zoom: Any,
    basemap_bootstrap_js: str,
    interaction_js: str,
) -> str:
    """The whole document.

    Args:
        title: Page title.
        style_obj: MapLibre style with the data sources and layers.
        center: ``[lon, lat]``.
        initial_zoom: Zoom at the start.
        overview_exit_zoom: Zoom below which an outer page returns to its overview.
        basemap_bootstrap_js: Script that adds the basemap.
        interaction_js: Script of :func:`interaction_script`.

    Returns:
        HTML text.
    """
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{title}</title>
  <link rel="stylesheet" href="{MAPLIBRE_CSS_CDN}">
  <script src="{MAPLIBRE_CDN}"></script>
  <script src="{PMTILES_CDN}"></script>
  <style>
    * {{ margin: 0; padding: 0; box-sizing: border-box; }}
    html, body {{ width: 100%; height: 100%; }}
    #map {{ width: 100%; height: 100%; }}
    .maplibregl-popup-content table {{ font-size: 12px; }}
  </style>
</head>
<body>
  {_custom_select_js()}
  <div id="map"></div>
  <script>
    const protocol = new pmtiles.Protocol();
    {tile_source_js()}

    const map = new maplibregl.Map({{
      container: 'map',
      style: {json.dumps(style_obj)},
      center: {json.dumps(center)},
      zoom: {initial_zoom},
      maxZoom: 24,
      // Slightly higher render resolution than the device default (sharper lines / text / icons).
      pixelRatio: Math.min(3, Math.max(1.5, (window.devicePixelRatio || 1) * 1.25)),
      // The OSM/OpenMapTiles attribution is added below as a compact (collapsed, click to expand) control.
      attributionControl: false,
    }});
    tileReader.watch(map);
    window.__map = map;
    // The library ignores the first notice of the container's size: a page that changes size while it opens (a tab in the background) kept a map of the old height.
    window.__fitMap = function() {{
      var el = map.getContainer(), c = map.getCanvas();
      if (el.clientWidth && el.clientHeight && (Math.abs(c.clientWidth - el.clientWidth) > 1 || Math.abs(c.clientHeight - el.clientHeight) > 1)) map.resize();
    }};
    ['load', 'idle'].forEach(function(e) {{ map.on(e, window.__fitMap); }});
    ['resize', 'focus', 'pageshow'].forEach(function(e) {{ window.addEventListener(e, window.__fitMap); }});
    document.addEventListener('visibilitychange', window.__fitMap);
    new ResizeObserver(window.__fitMap).observe(map.getContainer());
    // Exposed on `window` (2026-09-01, for `code.combined_map`'s zoom-based
    // overview<->city auto-switch): `const map` alone is only reachable
    // from code inside this same `<script>` block. The combined page reads
    // a per-city `map.html`'s live zoom via same-origin
    // `iframe.contentWindow.__mainMap.getZoom()`/`.on('zoomend', ...)` to
    // know when to drop back to its own all-cities overview map.
    window.__mainMap = map;
    // 2026-09-06, explicit user request -- `code.combined_map` reads this
    // (regex-parsed straight out of the saved HTML, same as `zoom: N`
    // above) as the zoom threshold for dropping back to the all-cities
    // overview when zooming out of this city; see `_bbox_fit_zoom`'s
    // `pad_factor` comment for why it's deliberately much lower than the
    // map's own startup zoom, not just one step lower.
    window.__overviewExitZoom = {overview_exit_zoom};
    {_TOPLEFT_CONTROLS_JS}
    {basemap_bootstrap_js}
    {interaction_js}
  </script>
  <script>{page_script()}</script>
</body>
</html>
"""
    return html
