"""The sources and layers of every group of a :class:`~fancymaps.map.hierarchy.MultiHierarchyMap`, in one MapLibre style."""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

from ...basemap.maplibre import _extract_score_interpolator
from ..hierarchy import HierarchyMap
from .hierarchy_map import MapLibreHierarchyMap


class Groups:
    """Collects the groups; layer and source ids are namespaced ``{group}:{level}``."""

    def __init__(self, out_dir: Path) -> None:
        """
        Args:
            out_dir: Folder of the HTML file; tile paths are written relative to it.
        """
        self.out_dir = out_dir
        self.all_sources: Dict[str, Any] = {}
        self.all_layers: List[Dict[str, Any]] = []
        self.popup_lookup_entries: List[str] = []
        self.group_layer_ids: Dict[str, List[str]] = {}
        self.interactive_layer_ids: List[str] = []
        # source name ("group:level") -> (column, stops) for every layer whose
        # color is a numeric-column interpolate expression -- lets the
        # scenario-editor computeAccess() port (transitLOS-side) turn a
        # recomputed score back into the exact tile color via
        # `window.__colorForValue`, see `_extract_score_interpolator`.
        self.score_interpolators: Dict[str, tuple[str, List[List[Any]]]] = {}
        # Logical "{group}:{level}" -> every real MapLibre source id backing it
        # (length 1 unless the level was tiled in H3-res4 chunks -- see
        # `fancymaps.tiles.levels.H3_CHUNK_ROW_THRESHOLD`). The
        # recolor API below (and `CENSUS_LEVEL`/`STREETS_LEVEL`-style JS
        # constants in transitlos/map/build.py) address levels by this logical
        # name, so a chunked level still behaves like one continuous
        # recolorable layer to callers.
        self.group_level_source_ids: Dict[str, List[str]] = {}
        # Parallel to `group_level_source_ids`, but LAYER ids (what
        # `map.setLayoutProperty` needs) rather than source ids -- populated
        # for every group, but only actually consumed by the manual
        # per-level toggle below (`special_group_levels`). Kept generic
        # (not special-cased to one group name) since any named group could
        # plausibly want this later.
        self.group_level_layer_ids: Dict[str, List[str]] = {}
        self.circle_symbol_paint: Dict[str, Any] = {}

    def _note_interpolators(self, gl_layer: Dict[str, Any], logical: str, seen_interp_for_level: set) -> None:
        """Keeps the column and colour stops of a level, so the page can recolour it with new values."""
        for color_prop in ("fill-color", "circle-color", "line-color"):
            paint_val = gl_layer.get("paint", {}).get(color_prop)
            if (
                isinstance(paint_val, list)
                and paint_val[:1] == ["coalesce"]
                and len(paint_val) == 3
            ):
                found = _extract_score_interpolator(paint_val[2])
                # Every chunk of a level shares the identical paint
                # expression, so only the first chunk's interpolator is
                # kept per logical level (avoids redundant overwrites).
                if found and logical not in seen_interp_for_level:
                    self.score_interpolators[logical] = found
                    seen_interp_for_level.add(logical)

    def _circle_symbol(self, gl_layer: Dict[str, Any]) -> None:
        """Turns a circle layer into an SDF icon on the polygon source."""
        # circle drawn as an SDF icon on the polygon source; the client shim (`circle_symbols_js.js`) turns the circle paint into icon properties
        self.circle_symbol_paint[gl_layer["id"]] = gl_layer["paint"]
        gl_layer["type"] = "symbol"
        gl_layer["paint"] = {"icon-opacity": 0}
        gl_layer["layout"] = {"icon-image": "__circle_sdf", "icon-allow-overlap": True, "icon-ignore-placement": True, "icon-size": 0.1}
        gl_layer["metadata"] = {"circle_symbol": True}

    def add(self, group_name: str, hmap: HierarchyMap, visible: bool) -> None:
        """Adds one group.

        Args:
            group_name: Name of the group in the page.
            hmap: A built hierarchy map.
            visible: Whether it is shown at the start.
        """
        rel_tiles_dir = os.path.relpath(Path(hmap.tiles_dir).resolve(), self.out_dir)
        sub = MapLibreHierarchyMap(hmap)
        sources, layers, popup_js_by_level, level_source_ids, level_layer_ids = (
            sub._sources_and_layers(rel_tiles_dir)
        )
        layer_ids: List[str] = []
        from_group = getattr(hmap, "symbol_source_group", None)
        if not from_group:
            for src_name, src in sources.items():
                self.all_sources[f"{group_name}:{src_name}"] = src
        for name, sids in level_source_ids.items():
            self.group_level_source_ids[f"{group_name}:{name}"] = [
                f"{group_name}:{sid}" for sid in sids
            ]
        seen_interp_for_level: set = set()
        for gl_layer in layers:
            gl_layer = dict(gl_layer)
            source_id = gl_layer["source"]
            full_source = f"{from_group or group_name}:{source_id}"
            # Plain level name, not chunk-suffixed: `source-layer` is the same across every chunk of a level.
            level_name = gl_layer["source-layer"]
            logical = f"{group_name}:{level_name}"
            self._note_interpolators(gl_layer, logical, seen_interp_for_level)
            gl_layer["id"] = f"{group_name}:{gl_layer['id']}"
            gl_layer["source"] = full_source
            if from_group and gl_layer["type"] == "circle":
                self._circle_symbol(gl_layer)
            gl_layer["layout"] = {**gl_layer.get("layout", {}), "visibility": "visible" if visible else "none"}
            self.all_layers.append(gl_layer)
            layer_ids.append(gl_layer["id"])
            self.group_level_layer_ids.setdefault(f"{group_name}:{level_name}", []).append(
                gl_layer["id"]
            )
        self.group_layer_ids[group_name] = layer_ids
        for level_name, popup_js in popup_js_by_level.items():
            for layer_id in level_layer_ids[level_name]:
                full_layer_id = f"{group_name}:{layer_id}"
                self.popup_lookup_entries.append(f"{json.dumps(full_layer_id)}: {popup_js}")
                self.interactive_layer_ids.append(full_layer_id)

    def hide_special(self, name: str, levels: Optional[List[str]]) -> None:
        """Only the first of the hand-picked levels starts visible.

        Args:
            name: Group of those levels.
            levels: The levels, first one shown.
        """
        if not levels:
            return
        for level in levels[1:]:
            for layer_id in self.group_level_layer_ids.get(f"{name}:{level}", []):
                for gl_layer in self.all_layers:
                    if gl_layer["id"] == layer_id:
                        gl_layer["layout"] = {"visibility": "none"}

    def shape_layer_types(self) -> Dict[str, str]:
        """``{layer id: type}`` of every fill and circle layer (the targets of the opacity controls)."""
        return {
            gl_layer["id"]: ("circle" if (gl_layer.get("metadata") or {}).get("circle_symbol") else gl_layer["type"])
            for gl_layer in self.all_layers
            if gl_layer["type"] in ("fill", "circle") or (gl_layer.get("metadata") or {}).get("circle_symbol")
        }

    def circle_layers(self) -> List[str]:
        """Ids of the circle layers (the targets of "Circle size by")."""
        return [
            gl_layer["id"] for gl_layer in self.all_layers if gl_layer["type"] == "circle" or (gl_layer.get("metadata") or {}).get("circle_symbol")
        ]

    def recolorable_sources(self) -> Dict[str, List[str]]:
        """``{group:level: source ids}`` of the levels whose features can be recoloured."""
        return {
            logical: sids
            for logical, sids in self.group_level_source_ids.items()
            if any(
                isinstance(self.all_sources.get(sid), dict) and "promoteId" in self.all_sources[sid]
                for sid in sids
            )
        }
