"""Sources, layers and popups of the levels of a hierarchy map."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional, TYPE_CHECKING

from ...layers import get_layer_type
from ...tiles.header import lazy_source
from ..hierarchy import MAX_NATIVE_TILE_ZOOM

if TYPE_CHECKING:
    from ...map.hierarchy import HierarchyMap


def _default_popup_js(popup_fields: Optional[List[str]]) -> str:
    """A popup function showing the fields as a table."""
    fields_json = json.dumps(popup_fields or [])
    return (
        "function(properties) {\n"
        f"  var fields = {fields_json};\n"
        "  if (!fields.length) { fields = Object.keys(properties).slice(0, 12); }\n"
        "  var html = '<table>';\n"
        "  fields.forEach(function(f) {\n"
        "    html += '<tr><td style=\"font-weight:600;padding-right:6px;\">' + f + "
        "'</td><td>' + properties[f] + '</td></tr>';\n"
        "  });\n"
        "  html += '</table>';\n"
        "  return html;\n"
        "}"
    )


def level_paint(hmap: "HierarchyMap", name: str) -> Dict[str, Any]:
    """MapLibre paint of one level, with the ``access_override`` colour on top.

    Args:
        hmap: The hierarchy map.
        name: Level name.

    Returns:
        Paint properties.
    """
    layer = hmap._layers[name]
    spec = get_layer_type(layer.layer_type)
    gdf = None
    if layer.style is not None:
        gdf = hmap.hierarchy.get_level(name)

    paint: Dict[str, Any] = dict(spec.default_paint)
    if layer.maplibre_paint is not None:
        paint.update(layer.maplibre_paint)
    elif layer.style is not None:
        paint.update(layer.style.maplibre_paint(kind=spec.kind, gdf=gdf))
    elif spec.kind == "polygon":
        paint.setdefault("fill-color", "#3388ff")
        paint.setdefault("fill-opacity", 0.4)
        paint.setdefault("fill-outline-color", "#333333")
    elif spec.kind == "circle":
        paint.setdefault("circle-color", "#3388ff")
        paint.setdefault("circle-opacity", 0.7)
    else:
        paint.setdefault("line-color", "#3388ff")
        paint.setdefault("line-width", 1)

    # Live-recolor plumbing: whenever a `computeAccess()`-style pass
    # sets a `access_override` feature-state entry (a color string)
    # on a fill/circle/line feature via `window.__setAccessOverride()`
    # (added below), it wins over the static/style-derived color --
    # with no source-data regeneration and no tile rebuild. Line
    # layers (streets) have no numeric access-score ramp of their
    # own (see `_maplibre_compute_access_js`'s docstring in
    # transitlos/map/build.py -- streets are highlighted with a
    # fixed color when "affected", not recolored along a ramp), but
    # they still need the coalesce-wrap so that highlight actually
    # has somewhere to land.
    color_prop = {
        "fill": "fill-color",
        "circle": "circle-color",
        "line": "line-color",
    }.get({"polygon": "fill", "circle": "circle", "line": "line"}[spec.kind])
    if color_prop and color_prop in paint:
        paint[color_prop] = [
            "coalesce",
            ["feature-state", "access_override"],
            paint[color_prop],
        ]
    return paint


def native_max_zoom(layer: Any, max_z: int) -> int:
    """Deepest zoom really tiled for a level (MapLibre overzooms beyond it only when the source says so).

    Args:
        layer: The ``MapLayer``.
        max_z: Last zoom of the level's band.

    Returns:
        The source ``maxzoom``.
    """
    if layer.native_zoom_range is not None:
        return min(layer.native_zoom_range[1], MAX_NATIVE_TILE_ZOOM)
    return min(max_z, MAX_NATIVE_TILE_ZOOM)


def source_config(tiles_dir: str, tiles_dir_rel: str, rel_pmtiles: str, name: str, id_col: Optional[str], native_max_z: int) -> Dict[str, Any]:
    """The MapLibre source of one tile archive.

    Args:
        tiles_dir: Tile folder on disk.
        tiles_dir_rel: The same folder as the page requests it.
        rel_pmtiles: Archive path below it.
        name: Level name.
        id_col: Column used as feature id, so feature state follows a feature across tiles.
        native_max_z: Deepest tiled zoom.

    Returns:
        The source definition.
    """
    pmtiles_url = f"pmtiles://{tiles_dir_rel}/{rel_pmtiles}"
    source_cfg: Dict[str, Any] = {
        "type": "vector",
        "url": pmtiles_url,
        "maxzoom": native_max_z,
    }
    # tile template + bounds / zooms from the archive's own header: MapLibre then reads nothing until a tile of this source is
    # needed (a `url` source has its header fetched at start-up, visible or not -- thousands of requests on a nationwide page)
    lazy = lazy_source(f"{tiles_dir_rel}/{rel_pmtiles}", Path(tiles_dir) / rel_pmtiles, native_max_z)
    if lazy is not None:
        source_cfg = {"type": "vector", **lazy}
    if id_col:
        source_cfg["promoteId"] = {name: id_col}
    return source_cfg
