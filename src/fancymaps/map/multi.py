"""``MultiHierarchyMap``: several hierarchy maps on one page."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple, Union

from .popup import add_to_folium
from .hierarchy import HierarchyMap
from .leaflet import open_multi_map


class MultiHierarchyMap:
    """Several hierarchy maps on one page: named ones are exclusive (radio buttons), overlays are checkboxes."""

    def __init__(
        self,
        named_hierarchy_maps: Dict[str, HierarchyMap],
        default: Optional[str] = None,
        basemap: Union[str, dict, Any] = "openfreemap_positron",
        tiles_dir: Optional[str] = None,
        overlay_hierarchy_maps: Optional[Dict[str, HierarchyMap]] = None,
        overlay_show: Optional[Dict[str, bool]] = None,
    ) -> None:
        """

        Args:
            named_hierarchy_maps: Mapping of display name -> :class:`HierarchyMap`, rendered as mutually-exclusive (radio) base layers.
            default: Name of the base-layer group shown by default.
            basemap: Shared basemap for the combined map.
            tiles_dir: If given, applied to every child :class:`HierarchyMap`.
            overlay_hierarchy_maps: Mapping of display name -> :class:`HierarchyMap`, rendered as independently togglable.
            overlay_show: Optional per-overlay initial visibility (defaults to visible/`True`).
        """
        if not named_hierarchy_maps:
            raise ValueError(
                "MultiHierarchyMap requires at least one named HierarchyMap"
            )
        self.named_hierarchy_maps = named_hierarchy_maps
        self.overlay_hierarchy_maps = overlay_hierarchy_maps or {}
        self.overlay_show = overlay_show or {}
        self.default = default or next(iter(named_hierarchy_maps))
        self.basemap = basemap
        self.tiles_dir = tiles_dir

        all_maps = {**named_hierarchy_maps, **self.overlay_hierarchy_maps}
        for group_name, hmap in all_maps.items():
            if hmap.tiles_dir is None and tiles_dir is not None:
                hmap.tiles_dir = str(Path(tiles_dir) / group_name)

    # ------------------------------------------------------------------
    def build(self, free_level_data: bool = False) -> "MultiHierarchyMap":
        """Build tiles for every child :class:`HierarchyMap` (base layers and overlays).

        Args:
            free_level_data: Forwarded to each child :meth:`HierarchyMap.build` -- see its docstring.
        """
        for hmap in list(self.named_hierarchy_maps.values()) + list(
            self.overlay_hierarchy_maps.values()
        ):
            hmap.build(free_level_data=free_level_data)
        return self
    def save(self, path: str) -> str:
        """Saves all groups on one Leaflet map.

        Args:
            path: Output HTML path.

        Returns:
            The path.
        """
        m = open_multi_map(self)
        maps = [*self.named_hierarchy_maps.values(), *self.overlay_hierarchy_maps.values()]
        add_to_folium(m, [layer for hmap in maps for layer in hmap._layers.values()])
        m.save(path)
        return path

    def save_maplibre(
        self,
        path: str,
        basemap: Union[str, dict] = None,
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
        extensions: Sequence[Callable[[], Tuple[str, str]]] = (),
    ) -> str:
        """Render every group via MapLibre GL JS + PMTiles, toggled by a radio-button switcher.

        Args:
            path: HTML file to write, next to the children's tiles folders.
            basemap: Basemap name or spec; ``None`` = the MapLibre default.
            title: Page title.
            radius_field_domains: ``{field: (min, max)}`` for the "Circle size by" control.
            opacity_field_domains: ``{field: (min, max)}`` for the "Opacity by" control.
            circle_fields: Fields offered in "Circle size by".
            opacity_fields: Fields offered in "Opacity by".
            default_circle_field: Field selected first in "Circle size by".
            field_labels: ``{field: display text}`` for those dropdowns.
            radius_field_domains_by_res: ``{H3 resolution: {field: (min, max)}}``: per-resolution circle domains.
            circle_zoom_bands: ``{H3 resolution: (min zoom, max zoom)}`` of each resolution's circles.
            special_group_levels: Levels of the special group shown one at a time (picked by hand, not by zoom).
            special_group_level_labels: ``{level: display text}`` for the special-level dropdown.
            special_group_name: Name of the special group.
            special_group_fallback_level: Special level shown below ``special_group_fallback_zoom`` while another special level is picked.
            special_group_fallback_zoom: Zoom below which the fallback level is shown.
            extensions: Page plugins; each returns ``(html, script)``.

        Returns:
            The written path.
        """
        from .maplibre import (
            save_multi_maplibre as _save_multi_maplibre,
            DEFAULT_BASEMAP,
        )

        return _save_multi_maplibre(
            self,
            path,
            basemap=basemap or DEFAULT_BASEMAP,
            title=title,
            radius_field_domains=radius_field_domains,
            opacity_field_domains=opacity_field_domains,
            circle_fields=circle_fields,
            opacity_fields=opacity_fields,
            default_circle_field=default_circle_field,
            field_labels=field_labels,
            radius_field_domains_by_res=radius_field_domains_by_res,
            circle_zoom_bands=circle_zoom_bands,
            special_group_levels=special_group_levels,
            special_group_level_labels=special_group_level_labels,
            special_group_name=special_group_name,
            special_group_fallback_level=special_group_fallback_level,
            special_group_fallback_zoom=special_group_fallback_zoom,
            extensions=extensions,
        )
