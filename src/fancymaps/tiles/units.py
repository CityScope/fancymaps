"""Tile writers for a national map built from many units."""
from __future__ import annotations

import logging
import shutil
import tempfile
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, Optional, Tuple, Union

import geopandas as gpd

logger = logging.getLogger(__name__)


def write_chunk(gdf: gpd.GeoDataFrame, level_name: str, id_col: str, property_cols: Any, min_zoom: int, max_zoom: int, tiles_dir: Path, chunk: str) -> None:
    """Tile one unit's rows of a level into ``<tiles_dir>/<level>/chunk_<chunk>.pmtiles`` (layer name = level name)."""
    from .pmtiles import generate_pmtiles_from_geoparquet

    gdf = gdf.to_crs(4326) if gdf.crs is not None and gdf.crs.to_epsg() != 4326 else gdf
    orig = id_col[len(level_name) + 2:] if id_col.startswith(f"_{level_name}_") else id_col   # the hierarchy stores ids under an internal name; keep both spellings
    if orig in gdf.columns:
        gdf = gdf.assign(**{id_col: gdf[orig]})
    keep = [c for c in dict.fromkeys([id_col, orig, *property_cols]) if c in gdf.columns]
    geom = gdf.geometry.name
    gdf = gdf[[*keep, geom]].copy()
    for c in keep:
        if gdf[c].dtype == "float64":
            gdf[c] = gdf[c].astype("float32")
    out_dir = Path(tiles_dir) / level_name
    out_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=str(tiles_dir)) as tmp:
        src = Path(tmp) / "rows.parquet"
        gdf.to_parquet(src)
        generate_pmtiles_from_geoparquet(src, out_dir / f"chunk_{chunk}.pmtiles", layer_name=level_name, min_zoom=int(min_zoom), max_zoom=int(max_zoom), property_cols=list(keep))


def _writer(loader: Callable[[str], Optional[gpd.GeoDataFrame]], units: Iterable[str]) -> Any:
    """Writer that tiles one level unit by unit."""
    units = list(units)

    def writer(level_name: str, id_col: Any, property_cols: Any, min_zoom: Any, max_zoom: Any, tiles_dir: Union[str, Path]) -> Any:
        """Tiles every unit of the level."""
        level_dir = Path(tiles_dir) / level_name
        if level_dir.is_dir():
            shutil.rmtree(level_dir)   # drop the chunks of a previous build
        for u in units:
            try:
                gdf = loader(u)
            except Exception as exc:  # noqa: BLE001 - one broken unit must not stop the others
                logger.error(f"{level_name}: {u} failed to load ({exc}); skipped")
                continue
            if gdf is None or not len(gdf):
                continue
            write_chunk(gdf, level_name, id_col, property_cols, min_zoom, max_zoom, Path(tiles_dir), u)
            logger.info(f"{level_name}: {u} tiled ({len(gdf):,} rows)")
            del gdf

    return writer


def make_writers(units: Iterable[str], h3: Callable, census: Callable, h3_resolutions: Any = (7, 8, 9, 10, 11), census_levels: Any = ("section",), extra: Optional[Dict] = None) -> Dict[Tuple[str, str], Callable]:
    """``{(map_kind, level_name): writer}`` for ``build_city_map(external_tile_writers=...)``; ``extra`` adds ready-made writers (streets, overlays)."""
    units = list(units)
    out: Dict[Tuple[str, str], Callable] = {}
    for r in h3_resolutions:
        out[("hexagons", f"h3_{r}")] = _writer(lambda u, r=r: h3(u, r, False), units)
        out[("circles", f"h3_{r}")] = _writer(lambda u, r=r: h3(u, r, True), units)
    for lv in census_levels:
        out[("census", f"census_{lv}")] = _writer(lambda u, lv=lv: census(u, lv), units)
    out.update(extra or {})
    return out
