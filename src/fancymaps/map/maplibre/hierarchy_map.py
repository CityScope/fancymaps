"""``MapLibreHierarchyMap``: one hierarchy as a MapLibre map."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Union

from ...basemap.maplibre import BASEMAP_STYLES, DEFAULT_BASEMAP, _client_basemap_js
from ...layers import get_layer_type
from ..hierarchy import HierarchyMap
from ..popup import with_popup_script
from .levels import _default_popup_js, level_paint, native_max_zoom, source_config
from .page import LIVE_LAYERS_JS, interaction_script, page_html, recolor_script
from .zoom import _bbox_fit_zoom

__all__ = ["LIVE_LAYERS_JS", "MapLibreHierarchyMap", "save_maplibre", "_default_popup_js"]


class MapLibreHierarchyMap:
    """Renders an already-built :class:`HierarchyMap` via MapLibre GL JS + PMTiles.

    Args:
        hmap: A :class:`~fancymaps.map.hierarchy.HierarchyMap` whose ``.build()`` has already been called.
    """

    def __init__(self, hmap: HierarchyMap) -> None:
        """Wrap a built ``HierarchyMap`` (its ``tiles_dir`` must be set) for rendering."""
        if not hmap.tiles_dir:
            raise ValueError("hmap.tiles_dir must be set (and build() already run)")
        self.hmap = hmap

    # ------------------------------------------------------------------
    def _level_pmtiles_chunks(self, name: str) -> List[str]:
        """Sorted chunk file names of a level; empty when it is a single ``{name}.pmtiles``."""
        level_dir = Path(self.hmap.tiles_dir) / name
        if not level_dir.is_dir():
            return []
        return sorted(p.name for p in level_dir.glob("chunk_*.pmtiles"))
    def _level_layers(self, name: str, band: tuple, tiles_dir_rel: str) -> tuple:
        """Sources and style layers of one level: one per tile archive (a level tiled in chunks has several).

        Returns:
            ``(sources, layers)`` with matching order.
        """
        hmap = self.hmap
        layer = hmap._layers[name]
        spec = get_layer_type(layer.layer_type)
        paint = level_paint(hmap, name)
        min_z, max_z = band
        native_max_z = native_max_zoom(layer, max_z)
        if name == hmap.fallback_level:
            # widen the style filter only: the deepest tile of the level's own band is overzoomed behind finer levels
            max_z = 24
        gl_type = {"polygon": "fill", "circle": "circle", "line": "line"}[spec.kind]
        id_col = (
            hmap.hierarchy.id_cols.get(name)
            if hasattr(hmap.hierarchy, "id_cols")
            else None
        )
        chunk_files = self._level_pmtiles_chunks(name)
        if chunk_files:
            pairs = [
                (f"{name}__chunk{i}", f"{name}/{fname}")
                for i, fname in enumerate(chunk_files)
            ]
        else:
            pairs = [(name, f"{name}.pmtiles")]

        sources: Dict[str, Any] = {}
        layers: List[Dict[str, Any]] = []
        for source_id, rel_pmtiles in pairs:
            sources[source_id] = source_config(hmap.tiles_dir, tiles_dir_rel, rel_pmtiles, name, id_col, native_max_z)
            gl_layer_id = (
                f"{name}_{gl_type}"
                if source_id == name
                else f"{name}_{gl_type}__{source_id.rsplit('__', 1)[-1]}"
            )
            layers.append({
                "id": gl_layer_id,
                "type": gl_type,
                "source": source_id,
                # same plain level name in every chunk, so feature-state code keyed by source-layer works
                "source-layer": name,
                "minzoom": min_z,
                "maxzoom": min(
                    max_z + 1, 24
                ),  # MapLibre style maxzoom must be <=24, and is exclusive vs. Folium's inclusive
                "paint": paint,
                **({"filter": layer.feature_filter} if layer.feature_filter else {}),
            })
        return sources, layers

    def _sources_and_layers(
        self, tiles_dir_rel: str
    ) -> tuple[
        Dict[str, Any],
        List[Dict[str, Any]],
        Dict[str, str],
        Dict[str, List[str]],
        Dict[str, List[str]],
    ]:
        """MapLibre sources and layers of every level: one per level, or one per chunk, sharing ``source-layer``.

        Returns:
            ``(sources, layers, popup_js_by_level, level_source_ids, level_layer_ids)`` where `level_source_ids`/`level_layer_ids` map each level name to *every* MapLibre source id / layer id generated for it.
        """
        hmap = self.hmap
        zoom_ranges = hmap.resolve_zoom_ranges()
        sources: Dict[str, Any] = {}
        layers: List[Dict[str, Any]] = []
        popup_js_by_level: Dict[str, str] = {}
        level_source_ids: Dict[str, List[str]] = {}
        level_layer_ids: Dict[str, List[str]] = {}

        for name in hmap.levels:
            layer = hmap._layers[name]
            level_sources, level_layers = self._level_layers(name, zoom_ranges[name], tiles_dir_rel)
            sources.update(level_sources)
            layers.extend(level_layers)
            level_source_ids[name] = list(level_sources)
            level_layer_ids[name] = [gl_layer["id"] for gl_layer in level_layers]
            if get_layer_type(layer.layer_type).interactive:
                popup_js_by_level[name] = layer.popup_js or _default_popup_js(
                    layer.popup_fields
                )

        return sources, layers, popup_js_by_level, level_source_ids, level_layer_ids

    def build_html(
        self,
        basemap: Union[str, Dict[str, Any]] = DEFAULT_BASEMAP,
        title: str = "Map",
    ) -> str:
        """The complete MapLibre HTML document as a string.

        Args:
            basemap: Basemap name or spec.
            title: Page title.

        Returns:
            The HTML.
        """
        hmap = self.hmap
        tiles_dir_name = Path(hmap.tiles_dir).name
        sources, layers, popup_js_by_level, level_source_ids, level_layer_ids = (
            self._sources_and_layers(tiles_dir_name)
        )

        bm = (
            BASEMAP_STYLES.get(basemap, basemap)
            if isinstance(basemap, str)
            else basemap
        )
        if "type" not in bm:
            bm = dict(bm)
            bm["type"] = "raster" if "tiles" in bm else "vector-style"
        all_layers = layers

        bounds = hmap.hierarchy.level_bounds(hmap.levels[0])
        center = [(bounds[0] + bounds[2]) / 2, (bounds[1] + bounds[3]) / 2]
        initial_zoom = _bbox_fit_zoom(bounds)
        # a much lower zoom, at which an outer page (several cities) goes back to its overview
        overview_exit_zoom = _bbox_fit_zoom(bounds, pad_factor=8.0)

        style_obj = {"version": 8, "sources": sources, "layers": all_layers}
        basemap_before_id_json = (
            json.dumps(all_layers[0]["id"]) if all_layers else "null"
        )
        basemap_bootstrap_js = _client_basemap_js(
            {"__initial": bm, "openfreemap_dark": BASEMAP_STYLES["openfreemap_dark"]},
            "__initial",
            basemap_before_id_json,
            with_controls=False,
        )

        interactive_layer_ids = [
            layer_id for name in popup_js_by_level for layer_id in level_layer_ids[name]
        ]
        # Build a JS lookup: layer id -> popup fn, and register click/hover handlers.
        # Every chunk source's layer id (if the level is chunked) maps to
        # the same popup fn, since the level's popup config doesn't vary
        # per chunk.
        popup_lookup_entries = []
        for name, popup_js in popup_js_by_level.items():
            for layer_id in level_layer_ids[name]:
                popup_lookup_entries.append(f"{json.dumps(layer_id)}: {popup_js}")
        popup_lookup_js = "{\n" + ",\n".join(popup_lookup_entries) + "\n}"
        recolorable_source_ids = {
            name: level_source_ids[name]
            for name in hmap.levels
            if get_layer_type(hmap._layers[name].layer_type).kind
            in ("polygon", "circle")
        }
        recolor_js = recolor_script(recolorable_source_ids)
        interaction_js = interaction_script(recolor_js, popup_lookup_js, interactive_layer_ids)
        page = page_html(title, style_obj, center, initial_zoom, overview_exit_zoom, basemap_bootstrap_js, interaction_js)
        return with_popup_script(page)

    def save(
        self,
        path: str,
        basemap: Union[str, Dict[str, Any]] = DEFAULT_BASEMAP,
        title: str = "Map",
    ) -> str:
        """Write the MapLibre HTML to ``path``.

        Args:
            path: HTML file to write, next to ``hmap.tiles_dir``.
            basemap: Basemap name or spec.
            title: Page title.

        Returns:
            The written path.
        """
        html = self.build_html(basemap=basemap, title=title)
        out = Path(path)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(html, encoding="utf-8")
        return str(out)


def save_maplibre(
    hmap: HierarchyMap,
    path: str,
    basemap: Union[str, Dict[str, Any]] = DEFAULT_BASEMAP,
    title: str = "Map",
) -> str:
    """Convenience wrapper: ``save_maplibre(hmap, "map_maplibre.html")``.

    Args:
        hmap: A built :class:`~fancymaps.map.hierarchy.HierarchyMap`.
        path: HTML file to write.
        basemap: Basemap name or spec.
        title: Page title.

    Returns:
        The written path.
    """
    return MapLibreHierarchyMap(hmap).save(path, basemap=basemap, title=title)
