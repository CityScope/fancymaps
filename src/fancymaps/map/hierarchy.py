"""``HierarchyMap``: tiling, zoom ranges and saving of one hierarchy."""

from __future__ import annotations

import gc
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, TYPE_CHECKING, Union

from .popup import Popup, add_to_folium
from ..basemap.tile_layers import MAP_MAX_ZOOM  # noqa: F401
from ..style.colors import ColorSpec  # noqa: F401
from ..tiles.levels import write_level_tiles
from ..tiles.resolution import assign_resolutions, validate_resolutions, fill_around_manual
from .layer_options import MAX_NATIVE_TILE_ZOOM, MapLayer  # noqa: F401
from .leaflet import build_folium_map, add_layer_control

if TYPE_CHECKING:
    from geohierarchy.core import GeoHierarchy
    import folium

__all__ = ["HierarchyMap", "MapLayer", "MultiHierarchyMap", "MAX_NATIVE_TILE_ZOOM", "ColorSpec"]


class HierarchyMap:
    """Renders a whole :class:`~geohierarchy.core.GeoHierarchy` as one interactive Leaflet map.

    Each level owns a zoom-resolution range; exactly one level's vector
    tiles are visible at any given zoom.
    """

    def __init__(
        self,
        hierarchy: "GeoHierarchy",
        levels: Optional[Sequence[str]] = None,
        basemap: Union[str, dict, Any] = "openfreemap_positron",
        tiles_dir: Optional[str] = None,
        resolutions: Optional[Dict[str, Any]] = None,
        use_pmtiles: bool = True,
        extract_xyz: bool = True,
        allow_overlapping_zoom_ranges: bool = False,
    ) -> None:
        """

        Args:
            allow_overlapping_zoom_ranges: If True, manually-specified zoom ranges are used as given, without requiring them to partition ``[0, 25]``.
            hierarchy: A :class:`~geohierarchy.core.GeoHierarchy`.
            levels: Level names to render.
            basemap: Preset name / dict / ``folium.TileLayer``.
            tiles_dir: Directory vector tiles are written to by :meth:`build`.
            resolutions: Optional manual ``{level.
            use_pmtiles: If True (default), generate and use PMTiles format.
            extract_xyz: If True (default), also extract a `{z}/{x}/{y}.pbf` XYZ directory tree from each level's `.pmtiles` during :meth:`build` -- required by :meth:`save` (Folium's Leaflet.VectorGrid-based renderer has no native PMTiles support).
        """
        self.hierarchy = hierarchy
        self.levels: List[str] = (
            list(levels) if levels is not None else list(hierarchy.geometries.keys())
        )
        self.basemap = basemap
        self.tiles_dir = tiles_dir
        self.use_pmtiles = use_pmtiles
        self.extract_xyz = extract_xyz
        self.allow_overlapping_zoom_ranges = allow_overlapping_zoom_ranges
        # level name -> callable(level_name, id_col, property_cols, min_zoom, max_zoom, tiles_dir) that writes
        # `<tiles_dir>/<level>/chunk_*.pmtiles` itself (see `build`); such levels are not tiled in-process.
        self.external_tile_writers: Dict[str, Any] = {}
        # level name -> frame with the id, geometry and a few columns: rows only the tiles have, joined chunk by chunk to save memory
        self.extra_rows: Dict[str, Any] = {}
        self._layers: Dict[str, MapLayer] = {name: MapLayer() for name in self.levels}
        self._manual_resolutions: Dict[str, Any] = {}
        if resolutions:
            for name, zr in resolutions.items():
                self.set_resolution(name, zr[0], zr[1])
        self._built_tiles: List[Path] = []
        # Opt-in: when set (see `set_fallback_level`), the MapLibre renderer
        # (`fancymaps.map.maplibre`) widens this level's rendered
        # `maxzoom` to the full range regardless of its own
        # `resolve_zoom_ranges()`-assigned band, so it keeps rendering
        # (MapLibre overzooms its last-generated tile automatically -- no
        # extra tiling needed) underneath every finer level instead of
        # disappearing once a finer level's band starts. Tile *generation*
        # (`build()`) is unaffected -- this level is still only physically
        # tiled across its own normal band; deeper zooms just reuse/scale
        # that same tile. `None` (default): no change, strict partition as
        # before. Folium's renderer (`save()`) ignores this -- Leaflet's
        # VectorGrid layer switching has no equivalent overzoom mechanism.
        self.fallback_level: Optional[str] = None
        # Name of another group of the same multi-map whose tiles this one reuses (MapLibre only). The layers keep their circle
        # styling but are drawn as an icon at each polygon's centre on that group's source: no tile set of their own.
        self.symbol_source_group: Optional[str] = None

    def set_fallback_level(self, level: str) -> "HierarchyMap":
        """Mark `level` (normally the coarsest) as an always-rendered fallback -- see `fallback_level`.

        Args:
            level: Name of a level of this map (normally the coarsest).

        Returns:
            This map (for chaining).

        Raises:
            KeyError: If ``level`` is not one of the map's levels.
        """
        if level not in self.levels:
            raise KeyError(
                f"Level '{level}' is not part of this HierarchyMap ({self.levels})"
            )
        self.fallback_level = level
        return self

    # ------------------------------------------------------------------
    def configure_level(self, name: str, **kwargs) -> "HierarchyMap":
        """Set per-level rendering options (see :class:`MapLayer` fields).

        Args:
            name: Level name (must be one of ``self.levels``).
            **kwargs: Any :class:`MapLayer` field; ``popup_js`` also takes a :class:`fancymaps.Popup`.

        Returns:
            ``self``, for chaining.
        """
        if name not in self._layers:
            raise KeyError(
                f"Level '{name}' is not part of this HierarchyMap ({self.levels})"
            )
        layer = self._layers[name]
        popup = kwargs.get("popup_js")
        if isinstance(popup, Popup):
            kwargs["popup_js"] = popup.js()
            if popup.columns:
                kwargs.setdefault("popup_fields", list(dict.fromkeys([*popup.columns, *popup.tiles])))
        for k, v in kwargs.items():
            if not hasattr(layer, k):
                raise TypeError(f"MapLayer has no field '{k}'")
            setattr(layer, k, v)
        return self

    def set_resolution(
        self, level: str, min_zoom: int, max_zoom: int
    ) -> "HierarchyMap":
        """Manually pin a level's zoom range, overriding auto-assignment.

        Args:
            level: Level name.
            min_zoom: Inclusive minimum zoom.
            max_zoom: Inclusive maximum zoom.

        Returns:
            ``self``, for chaining.
        """
        self._manual_resolutions[level] = (min_zoom, max_zoom)
        return self

    # ------------------------------------------------------------------
    def resolve_zoom_ranges(self) -> Dict[str, Any]:
        """Compute the final zoom range for every level (manual ranges kept, the rest assigned so that all partition ``[0, 25]``).

        Returns:
            Mapping of level name to ``(min_zoom, max_zoom)``.
        """
        manual = dict(self._manual_resolutions)

        if self.allow_overlapping_zoom_ranges and set(manual) == set(self.levels):
            return manual

        if not manual:
            result: Dict[str, Any] = assign_resolutions(
                self.hierarchy, levels=self.levels
            )
        else:
            result = fill_around_manual(self.hierarchy, self.levels, manual)

        validate_resolutions(result)
        return result
    def _level_properties(self, name: str) -> List[str]:
        """Columns the tiles of a level carry: popup fields and style column."""
        layer = self._layers[name]
        popup_fields = layer.popup_fields or []
        style_cols = [layer.style.column] if layer.style is not None else []
        return list(dict.fromkeys([*popup_fields, *style_cols]))

    def _zoom_band(self, name: str, zooms: tuple) -> tuple:
        """``(min, max)`` zoom really tiled."""
        layer = self._layers[name]
        min_z, max_z = zooms
        if layer.native_zoom_range is not None:
            native_min_z, native_max_z = layer.native_zoom_range
            return native_min_z, min(native_max_z, MAX_NATIVE_TILE_ZOOM)
        native_max_z = min(max_z, MAX_NATIVE_TILE_ZOOM)
        return min(min_z, native_max_z), native_max_z

    def _build_level(self, name: str, zooms: tuple) -> None:
        """Tiles one level, or hands it to its external writer."""
        id_col = self.hierarchy.id_cols[name]
        layer = self._layers[name]
        property_cols = self._level_properties(name)
        native_min_z, native_max_z = self._zoom_band(name, zooms)
        if name in self.external_tile_writers:
            # writes `<tiles_dir>/<name>/chunk_*.pmtiles` (MVT layer `name`)
            self.external_tile_writers[name](
                level_name=name,
                id_col=id_col,
                property_cols=property_cols,
                min_zoom=native_min_z,
                max_zoom=native_max_z,
                tiles_dir=Path(self.tiles_dir),
            )
            return

        # only the needed columns: the full table of a metro H3 level is very large
        gdf = self.hierarchy.get_level(name, columns=property_cols)
        buffer_frac = 0.02 if layer.buffer_frac is None else layer.buffer_frac
        result = write_level_tiles(
            gdf,
            name,
            self.tiles_dir,
            min_zoom=native_min_z,
            max_zoom=native_max_z,
            id_col=id_col,
            property_cols=property_cols,
            buffer_frac=buffer_frac,
            use_xyz=self.extract_xyz,
            extract_xyz_from_pmtiles=self.extract_xyz,
            extra=self.extra_rows.pop(name, None),
        )
        self._built_tiles.extend(result)
        del gdf
        gc.collect()

    def _free_level_data(self) -> None:
        """Keeps only the bounds columns of every level."""
        import polars as pl

        for name in self.levels:
            df = self.hierarchy.levels.get(name)
            if df is None:
                continue
            keep_cols = [
                c for c in ("minx", "miny", "maxx", "maxy") if c in df.columns
            ]
            self.hierarchy.levels[name] = (
                df.select(keep_cols) if keep_cols else pl.DataFrame()
            )
        gc.collect()

    def build(self, free_level_data: bool = False) -> "HierarchyMap":
        """Writes the tiles of every level under ``tiles_dir``; re-running overwrites them.

        Args:
            free_level_data: Then keep only the bounds of each level, to save memory. Not if a ``style`` needs the data later.

        Returns:
            ``self``.

        Raises:
            ValueError: If ``tiles_dir`` is not set.
        """
        if not self.tiles_dir:
            raise ValueError("tiles_dir must be set before calling build()")

        zoom_ranges = self.resolve_zoom_ranges()
        self._built_tiles = []
        for name in self.levels:
            self._build_level(name, zoom_ranges[name])
        if free_level_data:
            self._free_level_data()
        return self

    def _build_folium_map(self, existing_map: Optional["folium.Map"] = None, target: Any = None, key_prefix: str = "") -> Any:
        """See :func:`~fancymaps.map.leaflet.build_folium_map`."""
        return build_folium_map(self, existing_map=existing_map, target=target, key_prefix=key_prefix)

    def to_folium(self) -> Any:
        """Build and return the underlying ``folium.Map``, without saving to disk."""
        return self._build_folium_map()

    def save(self, path: str) -> str:
        """Render the map (basemap + vector-tile layers + legend) to an HTML file.

        Args:
            path: Output HTML file path.

        Returns:
            The path saved to.
        """
        m = self._build_folium_map()
        add_layer_control(m)
        add_to_folium(m, self._layers.values())
        m.save(path)
        return path

    # ------------------------------------------------------------------
    def save_maplibre(
        self, path: str, basemap: Union[str, dict] = None, title: str = "Map"
    ) -> str:
        """Render this map's base layers via MapLibre GL JS + PMTiles instead of Leaflet (base layers only: colours, popups, hover). Needs :meth:`build`.

        Args:
            path: HTML file to write, next to ``self.tiles_dir``.
            basemap: Basemap name or spec; ``None`` = the MapLibre default.
            title: Page title.

        Returns:
            The written path.
        """
        from .maplibre import save_maplibre as _save_maplibre, DEFAULT_BASEMAP

        return _save_maplibre(
            self, path, basemap=basemap or DEFAULT_BASEMAP, title=title
        )


from .multi import MultiHierarchyMap  # noqa: E402  (needs HierarchyMap)
