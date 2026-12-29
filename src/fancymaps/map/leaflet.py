"""Leaflet (folium) page of a hierarchy map: VectorGrid layers, popups, legend."""
from __future__ import annotations

import json
from typing import Any, Dict, Optional, TYPE_CHECKING

from ..basemap.tile_layers import build_tile_layer, MAP_MAX_ZOOM
from ..style.colors import build_vector_tile_layer_styles_js
from ..style.legend import build_legend
from .layer_options import MAX_NATIVE_TILE_ZOOM, _default_style_js, _popup_js_from_fields

if TYPE_CHECKING:
    from ..map.hierarchy import HierarchyMap
    from ..map.hierarchy import MultiHierarchyMap
    import folium
    import geopandas as gpd

VECTORGRID_CDN = (
    "https://unpkg.com/leaflet.vectorgrid@1.3.0/dist/Leaflet.VectorGrid.bundled.js"
)

# Opening the saved HTML directly (double-click / file://) silently fails:
# the basemap still renders (ordinary cross-origin https image requests,
# unaffected), but every vector-tile fetch is a same-origin-only local
# `fetch()` that browsers block under file://, with no visible error --
# just an empty map once you toggle past the basemap. Detecting and
# surfacing that beats a silent no-op.
_FILE_PROTOCOL_WARNING_HTML = """
<div id="file-protocol-warning" style="
    display:none; position:fixed; top:10px; left:50%; transform:translateX(-50%);
    z-index:10000; background:#fff3cd; color:#664d03; border:1px solid #ffda6a;
    padding:8px 14px; border-radius:4px; font-family:Arial, sans-serif;
    font-size:13px; box-shadow:0 1px 4px rgba(0,0,0,0.3); max-width:90%;">
  This map was opened as a local file (<code>file://</code>), so the
  geometry layers can't load -- browsers block local tile requests from a
  <code>file://</code> page. Serve this folder with a static server instead,
  e.g. <code>python -m http.server</code>, then open it via
  <code>http://localhost:...</code>.
</div>
<script>
if (window.location.protocol === "file:") {
  document.addEventListener("DOMContentLoaded", function() {
    var el = document.getElementById("file-protocol-warning");
    if (el) { el.style.display = "block"; }
  });
}
</script>
"""


# the open layer list and the legend leave room for the map on a phone
_PHONE_CSS = """<style>
@media (max-width:760px),(max-height:480px){
.leaflet-control-layers-expanded{max-height:32vh;overflow:auto;max-width:60vw;font-size:14px}
.leaflet-control-layers label{line-height:28px}
.hierarchy-legend{max-height:25vh;overflow:auto}
.leaflet-popup-content{max-height:50vh;overflow:auto}
}
</style>"""


def add_layer_control(m: "folium.Map") -> None:
    """Adds the open layer list, sized for phones too.

    Args:
        m: Map.
    """
    import folium

    folium.LayerControl(collapsed=False).add_to(m)
    m.get_root().header.add_child(folium.Element(_PHONE_CSS))


def _layer_js(hmap: "HierarchyMap", name: str, band: tuple, gdf: Optional["gpd.GeoDataFrame"], names: Dict[str, str]) -> str:
    """VectorGrid JavaScript of one level.

    Args:
        hmap: Hierarchy map.
        name: Level name.
        band: ``(min zoom, max zoom)``.
        gdf: Level table if the style needs it.
        names: JS variable names and key prefix.

    Returns:
        JavaScript.
    """
    layer = hmap._layers[name]
    map_var, target_var = names["map_var"], names["target_var"]
    key_prefix, safe_prefix = names["key_prefix"], names["safe_prefix"]
    if layer.style_js:
        style_body = layer.style_js
    elif layer.style is not None:
        style_body = layer.style.style_js(gdf, var_name=f"style_{name}")
    else:
        style_body = _default_style_js(name)

    if layer.popup_js:
        popup_body = layer.popup_js
    elif layer.popup_fields:
        popup_body = _popup_js_from_fields(layer.popup_fields)
    else:
        popup_body = None

    min_z, max_z = band
    if layer.native_zoom_range is not None:
        native_min_z, native_max_z = layer.native_zoom_range
        native_max_z = min(native_max_z, MAX_NATIVE_TILE_ZOOM)
    else:
        native_max_z = min(max_z, MAX_NATIVE_TILE_ZOOM)
        native_min_z = min_z
    # XYZ PBF URLs: the folder trees are extracted from the PMTiles for Leaflet.VectorGrid
    url = f"{hmap.tiles_dir}/{name}/{{z}}/{{x}}/{{y}}.pbf"
    style_entry = build_vector_tile_layer_styles_js(name, style_body)

    var_name = f"vg_{safe_prefix}{name}"
    registry_key = f"{key_prefix}{name}"
    block = [
        f"var {var_name} = L.vectorGrid.protobuf({json.dumps(url)}, {{",
        f"  minZoom: {min_z},",
        f"  maxZoom: {max_z},",
        f"  minNativeZoom: {native_min_z},",
        f"  maxNativeZoom: {native_max_z},",
        "  rendererFactory: L.canvas.tile,",
        f"  vectorTileLayerStyles: {{ {style_entry} }},",
        f"  interactive: {str(bool(popup_body or layer.tooltip_js)).lower()},",
        "});",
        f"{var_name}.addTo({target_var});",
        # Exposes every created vector-tile layer in a global registry, keyed by
        # (group-prefixed) level name, so page-level custom controls (e.g. an
        # opacity-by-field dropdown) can call `.redraw()` on the right layer(s)
        # after changing a style-affecting JS global -- VectorGrid doesn't restyle
        # already-rendered tiles on its own when a style function's external
        # inputs change. The prefix keeps two HierarchyMaps sharing level names
        # (as MultiHierarchyMap groups typically do) from clobbering each other.
        "window.__vgLayers = window.__vgLayers || {};",
        f"window.__vgLayers[{json.dumps(registry_key)}] = {var_name};",
    ]
    if popup_body:
        block.append(
            f"{var_name}.on('click', function(e) {{\n"
                    f"  var popupFn = {popup_body};\n"
                    f"  L.popup().setLatLng(e.latlng).setContent(popupFn(e.layer.properties)).openOn({map_var});\n"
                    f"}});"
        )
    if layer.tooltip_js:
        block.append(
            f"{var_name}.bindTooltip(function(e) {{\n"
                    f"  var tooltipFn = {layer.tooltip_js};\n"
                    f"  return tooltipFn(e.properties);\n"
                    f"}});"
        )
    return "\n".join(block)


def _vectorgrid_js_and_legend(
    hmap: "HierarchyMap",
    map_var: str,
    zoom_ranges: Dict[str, Any],
    target_var: Optional[str] = None,
    key_prefix: str = "",
) -> Any:
    """VectorGrid blocks of every level and the legend.

    Args:
        hmap: Hierarchy map.
        map_var: JS name of the map.
        zoom_ranges: Zooms per level.
        target_var: JS name the layers are added to.
        key_prefix: Namespace of JS names and ``window.__vgLayers``; needed when maps share level names.

    Returns:
        ``(javascript, legend or None)``.
    """
    names = {"map_var": map_var, "target_var": target_var or map_var, "key_prefix": key_prefix,
             "safe_prefix": "".join(c if c.isalnum() else "_" for c in key_prefix)}
    gdfs = {}
    vectorgrid_js_blocks = []
    for name in hmap.levels:
        gdf = None
        # read only for a derived style or legend: a metro H3 level is several GB
        if hmap._layers[name].style is not None:
            gdfs[name] = gdf = hmap.hierarchy.get_level(name)
        vectorgrid_js_blocks.append(_layer_js(hmap, name, zoom_ranges[name], gdf, names))

    legend = build_legend(hmap._layers, zoom_ranges, gdfs)
    return "\n\n".join(vectorgrid_js_blocks), legend


def build_folium_map(hmap: "HierarchyMap", existing_map: Optional["folium.Map"] = None, target: Any = None, key_prefix: str = "") -> Any:
    """Folium map with the layers of a hierarchy map.

    Args:
        hmap: Hierarchy map.
        existing_map: Map to add to.
        target: Group the layers are added to.
        key_prefix: Namespace of JS names.

    Returns:
        The folium map.
    """
    import folium

    zoom_ranges = hmap.resolve_zoom_ranges()
    if existing_map is None:
        # Extent only -- taken from the level's stored bounds columns
        # rather than by rebuilding the whole level (see `level_bounds`).
        bounds = hmap.hierarchy.level_bounds(
            hmap.levels[0]
        )  # minx, miny, maxx, maxy
        center = [(bounds[1] + bounds[3]) / 2, (bounds[0] + bounds[2]) / 2]
        m = folium.Map(
            location=center, zoom_start=12, max_zoom=MAP_MAX_ZOOM, tiles=None
        )
        base_layer = build_tile_layer(hmap.basemap)
        base_layer.add_to(m)
        m.get_root().html.add_child(folium.Element(_FILE_PROTOCOL_WARNING_HTML))
    else:
        m = existing_map

    map_var = m.get_name()
    target_var = target.get_name() if target is not None else map_var
    js_blocks, legend = _vectorgrid_js_and_legend(
        hmap, map_var, zoom_ranges, target_var=target_var, key_prefix=key_prefix
    )

    # Where this element ends up in folium's generated document is not
    # something we control precisely (folium/branca assemble the page
    # from several independently-ordered blocks), and it has bitten
    # this code twice already: once placed before the `map_XXXX`
    # variable's own declaration (ReferenceError), once nested inside
    # branca's already-<script>-wrapped `script` block (a literal
    # nested <script> tag breaks HTML parsing outright). The robust
    # fix is to stop caring about placement: always defer to the
    # window `load` event before touching `L.vectorGrid` or the map
    # variable, since by the time `load` fires every synchronous
    # <script> tag on the page -- Leaflet core, the VectorGrid plugin,
    # and folium's own map-init script -- has already run, regardless
    # of where in the document this element landed.
    script_el = folium.Element(
        f'<script src="{VECTORGRID_CDN}"></script>\n'
            f"<script>\n"
            f"window.addEventListener('load', function() {{\n"
            # called by the plugin on every click, gone from newer Leaflet
            f"L.DomEvent.fakeStop = L.DomEvent.fakeStop || function() {{ return true; }};\n"
            f"{js_blocks}\n"
            f"}});\n"
            f"</script>\n"
    )
    m.get_root().html.add_child(script_el)

    if legend is not None:
        m.add_child(legend)

    return m


def open_multi_map(multi: "MultiHierarchyMap") -> Any:
    """Folium map with one feature group per group of a multi map.

    Args:
        multi: Multi map.

    Returns:
        The folium map.
    """
    import folium

    first = next(iter(multi.named_hierarchy_maps.values()))
    bounds = first.hierarchy.level_bounds(first.levels[0])
    center = [(bounds[1] + bounds[3]) / 2, (bounds[0] + bounds[2]) / 2]

    m = folium.Map(
        location=center, zoom_start=12, max_zoom=MAP_MAX_ZOOM, tiles=None
    )
    base_layer = build_tile_layer(multi.basemap)
    base_layer.add_to(m)
    m.get_root().html.add_child(folium.Element(_FILE_PROTOCOL_WARNING_HTML))

    for group_name, hmap in multi.named_hierarchy_maps.items():
        fg = folium.FeatureGroup(
            name=group_name, overlay=False, show=(group_name == multi.default)
        )
        fg.add_to(m)
        hmap._build_folium_map(
            existing_map=m, target=fg, key_prefix=f"{group_name}:"
        )

    for group_name, hmap in multi.overlay_hierarchy_maps.items():
        fg = folium.FeatureGroup(
            name=group_name,
            overlay=True,
            show=multi.overlay_show.get(group_name, True),
        )
        fg.add_to(m)
        hmap._build_folium_map(
            existing_map=m, target=fg, key_prefix=f"{group_name}:"
        )

    add_layer_control(m)
    return m
