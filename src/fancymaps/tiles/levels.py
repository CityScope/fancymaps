"""Vector tile generation using the fastest available methods."""

from __future__ import annotations

import numpy as np
import os
import shutil
import tempfile
from pathlib import Path
from typing import Any, Iterable, List, Optional, Tuple

import geopandas as gpd
import pandas as pd
import polars as pl

# Import fast tile generation functions
from .pmtiles import (
    generate_pmtiles_from_geoparquet,
    generate_xyz_tiles_from_geoparquet,
    HAS_FREESTILER,
)

# Import PMTiles extraction function
from .xyz import extract_xyz_from_pmtiles as _extract_xyz_from_pmtiles

# Row-count threshold above which a level is tiled in H3-resolution-4
# chunks (~1,770 km^2 each) instead of a single whole-level freestiler
# call. freestiler's `freestile_file` builds every zoom level for the
# entire input GeoDataFrame in one Rust call, which has repeatedly
# OOM-killed real production builds on our largest levels (e.g. Boston's
# statewide census "block" level, ~103,000 polygons, combined with its
# ~1.6M-row H3 grid, under a 20GB memory cgroup cap). Splitting a large
# level into many small per-chunk `.pmtiles` files keeps each Rust call's
# peak memory bounded by chunk size instead of level size. Tunable; kept
# as a plain module constant rather than a hardcoded literal so it's easy
# to adjust without hunting through the function body.
#
# Small-to-medium levels (the overwhelming common case -- every level in
# every city smaller than Boston) stay well under this threshold and are
# tiled exactly as before, as a single `{level_name}.pmtiles` file.
H3_CHUNK_ROW_THRESHOLD = 150_000

# H3 resolution used to *start* partitioning an oversized level into
# chunks. This is only a starting point, not a guarantee: chunking is now
# adaptive (see `_adaptive_h3_chunk_keys` below) because a FIXED resolution
# does not bound any individual chunk's row count for a geographically
# concentrated dataset. Real 2026-08-30 evidence from Boston's metro H3
# grid (1,133,434 rows, native resolution 11): partitioning by resolution-4
# parent alone produces only 12 chunks, and the densest one (downtown
# Boston) holds 430,653 rows -- nearly 3x `H3_CHUNK_ROW_THRESHOLD` -- so
# `freestile_file` was still being invoked on a chunk far larger than the
# threshold was meant to cap, which is exactly what OOM-killed the tile
# build ("tile pool capped at 1 worker(s)" with no further output). Any
# chunk still over threshold at this resolution is recursively re-split at
# the next finer resolution until it fits (or `H3_CHUNK_MAX_RESOLUTION` is
# reached). For the same Boston data, resolution 5 alone already brings
# the densest chunk down to 86,924 rows (46 chunks total) -- comfortably
# under threshold -- so the recursion in practice only goes one level deep
# for real-world skew.
H3_CHUNK_RESOLUTION = 4

# Hard cap on how deep adaptive chunking will recurse. For H3-grid levels
# (rows carrying an `h3_cell` column) this is moot in practice -- resolution
# is already clamped to the level's own native resolution, at which point
# every "chunk" is a single row. For non-H3 polygon levels (census
# tract/blockgroup/block, chunked by representative-point lat/lng), this
# bounds recursion depth in the pathological case of many rows sharing
# (almost) the same representative point, at the cost of accepting a
# still-oversized chunk rather than recursing forever.
H3_CHUNK_MAX_RESOLUTION = 9


def prep_level_gdf(
    gdf: gpd.GeoDataFrame,
    id_col: str,
    property_cols: Iterable[str],
) -> Tuple[gpd.GeoDataFrame, List[str]]:
    """Reproject/trim a level's geometry to the columns needed for tiling.

    Args:
        gdf: The level's geometries.
        id_col: Id column kept on every feature.
        property_cols: Other columns kept on the features.

    Returns:
        ``(gdf in EPSG:4326 with only the kept columns, list of kept columns)``.
    """
    if gdf.crs is not None and gdf.crs.to_epsg() != 4326:
        gdf = gdf.to_crs(4326)

    keep_cols = [id_col] + [
        c for c in property_cols if c in gdf.columns and c != id_col
    ]
    keep_cols = [c for c in dict.fromkeys(keep_cols) if c in gdf.columns]
    work = gdf[[*keep_cols, gdf.geometry.name]].copy()
    if work.geometry.name != "geometry":
        work = work.rename(columns={work.geometry.name: "geometry"}).set_geometry(
            "geometry"
        )

    work = work[work.geometry.notna() & ~work.geometry.is_empty]
    return work, keep_cols


def _h3_keys_at_resolution(gdf: gpd.GeoDataFrame, resolution: int) -> "pl.Series":
    """H3 cell of every row at ``resolution``: the parent of ``h3_cell`` (never finer than the cell), else the cell of the representative point."""
    import h3

    if "h3_cell" in gdf.columns:
        cells = gdf["h3_cell"].astype(str).tolist()
        if cells:
            resolution = min(resolution, h3.get_resolution(cells[0]))
        parents = [h3.cell_to_parent(c, resolution) for c in cells]
        return pl.Series("_h3_chunk", parents)

    pts = gdf.geometry.representative_point()
    keys = [h3.latlng_to_cell(pt.y, pt.x, resolution) for pt in pts]
    return pl.Series("_h3_chunk", keys)


def _adaptive_h3_chunk_keys(
    gdf: gpd.GeoDataFrame,
    threshold: int = H3_CHUNK_ROW_THRESHOLD,
    base_resolution: int = H3_CHUNK_RESOLUTION,
    max_resolution: int = H3_CHUNK_MAX_RESOLUTION,
) -> "pd.Series":
    """Chunk key ``res{r}_{cell}`` per row, splitting cells finer while over ``threshold`` rows, up to ``max_resolution``.

    One fixed resolution does not bound chunk size in dense areas.
    """
    import pandas as pd

    keys = pd.Series(index=gdf.index, dtype=object)

    def _assign(sub_gdf: gpd.GeoDataFrame, resolution: int) -> None:
        """Splits rows into finer cells until each chunk is small."""
        cell_keys = _h3_keys_at_resolution(sub_gdf, resolution).to_pandas()
        cell_keys.index = sub_gdf.index
        for cell, idx in cell_keys.groupby(cell_keys).groups.items():
            if len(idx) > threshold and resolution < max_resolution:
                _assign(sub_gdf.loc[idx], resolution + 1)
            else:
                keys.loc[idx] = f"res{resolution}_{cell}"

    _assign(gdf, base_resolution)
    return keys


def _die_with_parent() -> None:
    """Pool initializer: on Linux the worker gets SIGTERM when its parent dies, so a killed build never leaves tilers running (and holding memory)."""
    try:
        import ctypes
        import signal

        ctypes.CDLL("libc.so.6", use_errno=True).prctl(1, signal.SIGTERM)   # PR_SET_PDEATHSIG = 1
    except Exception:  # noqa: BLE001 -- not Linux: nothing to do
        pass


def _tile_chunk(src: str, dst: str, level_name: str, min_zoom: int, max_zoom: int) -> str:
    """One chunk's parquet -> pmtiles (module level so it can run in a worker process)."""
    generate_pmtiles_from_geoparquet(Path(src), Path(dst), layer_name=level_name, min_zoom=min_zoom, max_zoom=max_zoom, quiet=True)
    return dst


def _rows_of(gdf: gpd.GeoDataFrame, extra: Optional[gpd.GeoDataFrame], idx: np.ndarray) -> gpd.GeoDataFrame:
    """Rows by position in the level followed by ``extra``."""
    if extra is None:
        return gdf.iloc[idx].reset_index(drop=True)
    mine, more = gdf.iloc[idx[idx < len(gdf)]], extra.iloc[idx[idx >= len(gdf)] - len(gdf)]
    return _joined(mine, more)


def _like(extra: gpd.GeoDataFrame, gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """``extra`` in the CRS and with the geometry name of ``gdf``."""
    name = gdf.geometry.name
    extra = extra.to_crs(gdf.crs)
    return extra if extra.geometry.name == name else extra.rename_geometry(name)


def _joined(gdf: gpd.GeoDataFrame, extra: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Both frames with the columns of the first; a column ``extra`` lacks has no value."""
    more = extra.reindex(columns=gdf.columns)
    lacking = [c for c in gdf.columns if c not in extra.columns]
    more = more.astype({c: gdf[c].dtype if gdf[c].dtype.kind == "f" else object for c in lacking})
    return gpd.GeoDataFrame(pd.concat([gdf, more], ignore_index=True), geometry=gdf.geometry.name, crs=gdf.crs)


def _tile_chunks(gdf: gpd.GeoDataFrame, chunk_keys: Any, level_name: str, level_dir: Path, tiles_dir: Path, min_zoom: int, max_zoom: int,
                 extra: Optional[gpd.GeoDataFrame] = None) -> List[tuple]:
    """Tiles each chunk in worker processes (``GEOHIERARCHY_TILE_WORKERS``); returns the jobs."""
    jobs: List[tuple] = []
    tmp_dir = Path(tempfile.mkdtemp(prefix=f"chunks_{level_name}_", dir=str(tiles_dir)))
    try:
        for chunk_key, idx in chunk_keys.groupby(chunk_keys).groups.items():
            src = tmp_dir / f"{chunk_key}.parquet"
            _rows_of(gdf, extra, np.asarray(idx)).to_parquet(src)
            jobs.append((str(src), str(level_dir / f"chunk_{chunk_key}.pmtiles"), level_name, int(min_zoom), int(max_zoom)))
        workers = int(os.environ.get("GEOHIERARCHY_TILE_WORKERS", max(1, min((os.cpu_count() or 2) - 2, 12))))
        if workers <= 1 or len(jobs) < 4:
            for j in jobs:
                _tile_chunk(*j)
        else:
            import multiprocessing as mp
            from concurrent.futures import ProcessPoolExecutor

            with ProcessPoolExecutor(workers, mp_context=mp.get_context("spawn"), initializer=_die_with_parent) as ex:
                list(ex.map(_tile_chunk, *zip(*jobs), chunksize=max(1, len(jobs) // (workers * 8))))
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
    return jobs


def _chunks_to_xyz(pmtiles_paths: List[Path], tiles_dir: Path, level_name: str) -> List[Path]:
    """Extracts all chunks into one XYZ folder (their tiles do not collide)."""
    seen: List[Path] = []
    for pmtiles_path in pmtiles_paths:
        xyz_dir = _extract_xyz_from_pmtiles(
            pmtiles_path,
            tiles_dir,
            layer_name=level_name,
            overwrite=False,
            quiet=True,
        )
        if xyz_dir not in seen:
            seen.append(xyz_dir)
    return seen


def _write_level_tiles_chunked(
    gdf: gpd.GeoDataFrame,
    level_name: str,
    tiles_dir: Path,
    min_zoom: int,
    max_zoom: int,
    use_xyz: bool = False,
    extract_xyz_from_pmtiles: bool = True,
    extra: Optional[gpd.GeoDataFrame] = None,
) -> List[Path]:
    """Tiles a level over ``H3_CHUNK_ROW_THRESHOLD`` rows as ``{level_name}/chunk_{key}.pmtiles``.

    Features go whole into one chunk (the tiler clips per tile). freestiler cannot merge archives, so the page adds one source per
    chunk, all with ``source-layer`` = level name.
    """
    import gc

    level_dir = tiles_dir / level_name
    if level_dir.exists():
        shutil.rmtree(level_dir)
    level_dir.mkdir(parents=True, exist_ok=True)

    # A rebuild can flip a level between chunked/unchunked (e.g. a study's
    # AOI grows past H3_CHUNK_ROW_THRESHOLD between runs). Clear the
    # unchunked single-file output from a prior build so a stale
    # `{level_name}.pmtiles` doesn't linger alongside the new chunk
    # directory -- harmless to the maplibre consumer (which only looks for
    # one or the other, preferring the chunk directory) but confusing on
    # disk and wasted space otherwise.
    stale_single_file = tiles_dir / f"{level_name}.pmtiles"
    stale_single_file.unlink(missing_ok=True)

    keyed = gdf
    if extra is not None:
        cols = [c for c in ("h3_cell", gdf.geometry.name) if c in gdf.columns]
        keyed = _joined(gdf[cols], extra[cols])
    chunk_keys = _adaptive_h3_chunk_keys(keyed)
    del keyed
    gdf = gdf.reset_index(drop=True)
    chunk_keys = chunk_keys.reset_index(drop=True)

    jobs = _tile_chunks(gdf, chunk_keys, level_name, level_dir, tiles_dir, min_zoom, max_zoom, extra)
    pmtiles_paths: List[Path] = [Path(j[1]) for j in jobs]

    del gdf
    gc.collect()

    if use_xyz and extract_xyz_from_pmtiles:
        return _chunks_to_xyz(pmtiles_paths, tiles_dir, level_name) + pmtiles_paths

    return pmtiles_paths


def significant(values: np.ndarray, figures: int = 3) -> np.ndarray:
    """Numbers rounded to a number of significant figures.

    Args:
        values: Numbers; missing ones stay missing.
        figures: Figures kept.

    Returns:
        ``float32`` array.
    """
    a = np.asarray(values, dtype="float64")
    with np.errstate(divide="ignore", invalid="ignore"):
        power = np.where((a == 0) | ~np.isfinite(a), 0, figures - 1 - np.floor(np.log10(np.abs(a))))
    scale = 10.0 ** np.abs(power)
    return np.where(power >= 0, np.round(a * scale) / scale, np.round(a / scale) * scale).astype("float32")


def _trim_for_tiles(gdf: gpd.GeoDataFrame, id_col: str, property_cols: Iterable[str]) -> gpd.GeoDataFrame:
    """Keeps the tiled columns and shortens floats so tiles compress."""
    # Keep only the columns we need for tiling
    # id_col and property_cols are the attribute columns, plus geometry
    keep_cols = []
    if id_col in gdf.columns:
        keep_cols.append(id_col)
    keep_cols.extend([c for c in property_cols if c in gdf.columns and c != id_col])
    # Ensure geometry column is included
    geom_col = gdf.geometry.name
    if geom_col not in keep_cols:
        keep_cols.append(geom_col)

    # Filter to only the columns we have. Callers that already pass a
    # pre-trimmed `gdf` (e.g. `HierarchyMap.build()`, via
    # `GeoHierarchy.get_level(name, columns=property_cols)`) skip the
    # reselect + `.copy()` here entirely -- on a metro-scale H3 level
    # (1M+ rows), an unconditional `.copy()` of an already-correctly-
    # shaped frame doubled peak memory for zero benefit.
    present_keep_cols = [c for c in keep_cols if c in gdf.columns]
    if list(gdf.columns) != present_keep_cols:
        gdf = gdf[present_keep_cols].copy()

    # Downcast float64 property columns to float32 before writing to
    # GeoParquet. Vector tile properties are already lossy (geometry is
    # snapped to the tile pixel grid, styling reads coarse-grained
    # buckets/gradients), so float32's ~7 significant digits are more
    # precision than a rendered map can show -- but on a level with many
    # numeric columns (e.g. Boston's 100+ census/derived fields at H3
    # resolution 11, ~1.6M rows), this halves the numeric payload's
    # memory footprint at exactly the point (pre-tiling temp file) where
    # peak memory has repeatedly OOM-killed large tile builds.
    float64_cols = [
        c for c in present_keep_cols if c != geom_col and gdf[c].dtype == "float64"
    ]
    if float64_cols:
        gdf[float64_cols] = gdf[float64_cols].astype("float32")
    # The digits a map does not show make tiles heavy and compress poorly; whole numbers (counts, codes) stay exact.
    for c in present_keep_cols:
        if c != geom_col and gdf[c].dtype == "float32":
            a = gdf[c].to_numpy(dtype="float32", copy=True)
            fin = a[np.isfinite(a)]
            if fin.size and not np.all(fin == np.round(fin)):
                gdf[c] = significant(a)
    return gdf


def _write_single(gdf: gpd.GeoDataFrame, level_name: str, tiles_dir: Path, min_zoom: int, max_zoom: int, to_xyz: bool) -> List[Path]:
    """One ``{level_name}.pmtiles``, and the XYZ folder if asked."""
    # Symmetric to the chunked branch's stale-single-file cleanup: a
    # rebuild can flip a level from chunked back to unchunked (e.g. the
    # threshold changes, or the AOI shrinks), so clear a stale chunk
    # directory from a prior build before writing the single-file
    # output.
    stale_chunk_dir = tiles_dir / level_name
    if stale_chunk_dir.is_dir():
        shutil.rmtree(stale_chunk_dir)

    # Save to temporary GeoParquet using geopandas
    # This ensures proper geo metadata (CRS) is written to the file
    with tempfile.NamedTemporaryFile(suffix=".parquet", delete=False) as tmp:
        tmp_path = Path(tmp.name)

    try:
        gdf.to_parquet(tmp_path)

        # `freestile_file` reads `tmp_path` directly in Rust; the
        # in-memory `gdf` (and any lingering copy pandas/geopandas made
        # while writing it) is pure overhead from this point on, and on
        # a metro-scale level (1M+ rows, 100+ columns) can itself be
        # a large chunk of the process's resident memory right as the
        # Rust tiler needs its own headroom to build every zoom level.
        import gc

        del gdf
        gc.collect()

        # Always generate PMTiles first
        pmtiles_path = tiles_dir / f"{level_name}.pmtiles"
        generate_pmtiles_from_geoparquet(
            tmp_path,
            pmtiles_path,
            layer_name=level_name,
            min_zoom=min_zoom,
            max_zoom=max_zoom,
            quiet=True,
        )

        # If XYZ is requested, extract from PMTiles
        if to_xyz:
            xyz_dir = _extract_xyz_from_pmtiles(
                pmtiles_path,
                tiles_dir,
                layer_name=level_name,
                overwrite=True,
                quiet=True,
            )
            return [xyz_dir, pmtiles_path]  # Return both
        else:
            return [pmtiles_path]
    finally:
        tmp_path.unlink(missing_ok=True)


def write_level_tiles(
    gdf: gpd.GeoDataFrame,
    level_name: str,
    tiles_dir: str,
    min_zoom: int,
    max_zoom: int,
    id_col: str,
    property_cols: Iterable[str],
    buffer_frac: float = 0.02,
    use_xyz: bool = False,
    extract_xyz_from_pmtiles: bool = True,
    extra: Optional[gpd.GeoDataFrame] = None,
) -> List[Path]:
    """Vector tiles (PMTiles) of one level.

    Args:
        gdf: Level geometry.
        level_name: Level and MVT layer name.
        tiles_dir: Root folder.
        min_zoom: First zoom.
        max_zoom: Last zoom.
        id_col: Feature id column.
        property_cols: Other columns kept.
        buffer_frac: Tile buffer (fallback tiler only).
        use_xyz: Also write the XYZ tree.
        extract_xyz_from_pmtiles: Set False to skip that tree.
        extra: More rows with the id, the geometry and some of the columns, joined chunk by chunk to save memory.

    Returns:
        Written paths: ``{level_name}.pmtiles`` or the chunk files, after the XYZ folder if asked.
        Without freestiler a slower Python tiler is used.
    """
    tiles_dir = Path(tiles_dir)
    tiles_dir.mkdir(parents=True, exist_ok=True)

    # For fast implementation, we use freestiler
    if HAS_FREESTILER:
        # Freestiler requires EPSG:4326 geometry
        if gdf.crs is not None and gdf.crs.to_epsg() != 4326:
            print(
                f"  Reprojecting {level_name} from {gdf.crs.to_epsg()} to EPSG:4326..."
            )
            gdf = gdf.to_crs(4326)

        gdf = _trim_for_tiles(gdf, id_col, property_cols)
        if extra is not None and len(extra):
            extra = _trim_for_tiles(_like(extra, gdf), id_col, property_cols)
            whole = [c for c in gdf.columns if c not in extra.columns and gdf[c].dtype.kind in "iu"]
            gdf = gdf.astype({c: "float32" for c in whole})   # a whole number cannot be missing
            if len(gdf) + len(extra) <= H3_CHUNK_ROW_THRESHOLD:
                gdf, extra = _joined(gdf, extra), None
        else:
            extra = None

        if extra is not None or len(gdf) > H3_CHUNK_ROW_THRESHOLD:
            return _write_level_tiles_chunked(
                gdf,
                level_name,
                tiles_dir,
                min_zoom,
                max_zoom,
                use_xyz=use_xyz,
                extract_xyz_from_pmtiles=extract_xyz_from_pmtiles,
                extra=extra,
            )

        return _write_single(gdf, level_name, tiles_dir, min_zoom, max_zoom, use_xyz and extract_xyz_from_pmtiles)

    # Fall back to old method if freestiler not available
    # This maintains backward compatibility
    from .zoom_tiles import write_level_tiles as write_level_tiles_slow

    if extra is not None and len(extra):
        gdf = _joined(gdf, _like(extra, gdf))
    return write_level_tiles_slow(
        gdf,
        level_name,
        tiles_dir,
        min_zoom,
        max_zoom,
        id_col,
        property_cols,
        buffer_frac,
    )


def write_level_zoom_tiles(
    work: gpd.GeoDataFrame,
    level_name: str,
    tiles_dir: str,
    z: int,
    keep_cols: List[str],
    buffer_frac: float = 0.02,
) -> List[Path]:
    """Tile one level's already-prepped geometry at a single zoom level.

    Args:
        work: Geometries prepared by :func:`prep_level_gdf`.
        level_name: Name of the level (tile sub-folder).
        tiles_dir: Root folder of the tiles.
        z: Zoom level to write.
        keep_cols: Columns written on each feature.
        buffer_frac: Tile buffer as a fraction of the tile size.

    Returns:
        Paths of the written tiles.
    """
    # This is a fallback for old code that calls this directly
    # The fast implementation generates all zooms in one call

    # For now, use the old method to avoid issues with single-zoom freestiler calls
    # freestiler is optimized for generating all zooms at once, not one at a time
    from .zoom_tiles import write_level_zoom_tiles as write_level_zoom_tiles_slow

    return write_level_zoom_tiles_slow(
        work, level_name, tiles_dir, z, keep_cols, buffer_frac
    )

    # Future: Implement a smarter approach that batches single-zoom calls
    # or modifies HierarchyMap.build() to generate all zooms at once


# Re-export the fast functions for direct use
__all__ = [
    "prep_level_gdf",
    "write_level_tiles",
    "write_level_zoom_tiles",
    "generate_pmtiles_from_geoparquet",
    "generate_xyz_tiles_from_geoparquet",
    "HAS_FREESTILER",
]
