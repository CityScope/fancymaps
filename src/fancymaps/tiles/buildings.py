"""Building footprint tiles.

``<out_dir>/buildings.pmtiles`` (layer ``buildings``) has ``bid``, ``height_m``, ``area_m2``, the cadaster attributes of the source and
``h3_<res>``, the cell of the centre, so buildings take the colour of their cell. pycensus cadaster loaders give the needed columns.
"""
from __future__ import annotations

from typing import Any, Optional, Union

import tempfile
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd

#: optional per-building columns of the unified cadaster schema carried into the tiles (name -> text | int | float)
INFO_COLUMNS = {"use_class": "text", "built_area_m2": "int", "floors_above": "int", "year_built": "int", "population_night": "float", "population_day": "float"}
DEFAULT_HEIGHT_M = 6.0   # a footprint without a height (floors x 3 m would be better when known)


def building_table(buildings: gpd.GeoDataFrame, res: int = 11, min_height_m: float = 3.0, simplify_m: float = 0.8, min_area_m2: float = 12.0,
                   cell_values: Optional[pd.DataFrame] = None) -> gpd.GeoDataFrame:
    """`bid`, `height_m` (whole metres, filled, at least `min_height_m`), `h3_<res>` (the cell of the footprint's representative point) and
    `geometry` (4326), light: footprints are simplified to `simplify_m` (a building's outline needs no finer detail than that on a map), reduced
    to their outer ring (courtyards are not drawn), and those under `min_area_m2` (sheds, GBA noise) dropped.
    `cell_values`: numeric columns indexed by cell of `res`, copied onto the buildings of each cell."""
    import h3

    b = buildings[buildings.geometry.notna() & ~buildings.geometry.is_empty].reset_index(drop=True)
    utm = b.estimate_utm_crs()
    g = b.geometry.to_crs(utm)
    g = g.simplify(simplify_m, preserve_topology=True)
    g = g.map(lambda x: x if x.geom_type != "MultiPolygon" else max(x.geoms, key=lambda p: p.area))   # a multi-part footprint: its main part
    g = g.map(lambda x: x if x.geom_type != "Polygon" or not len(x.interiors) else type(x)(x.exterior))
    keep = (g.area >= min_area_m2) & ~g.is_empty & g.is_valid
    b, g = b[keep.to_numpy()].reset_index(drop=True), g[keep.to_numpy()].reset_index(drop=True)
    b = b.assign(geometry=gpd.GeoSeries(g.to_numpy(), crs=utm).to_crs(4326).to_numpy()).set_geometry("geometry", crs=4326)
    pts = b.geometry.representative_point()
    h = b["height_m"].to_numpy(float) if "height_m" in b.columns else np.full(len(b), np.nan)
    h = np.where(np.isfinite(h) & (h > 0), np.maximum(h, min_height_m), DEFAULT_HEIGHT_M)
    cells = [h3.latlng_to_cell(y, x, res) for x, y in zip(pts.x, pts.y)]
    cols = {"bid": np.arange(1, len(b) + 1, dtype=np.int64), "height_m": np.round(h).astype(np.int16), f"h3_{res}": cells,
            "area_m2": np.round(g.area.to_numpy()).astype(np.int32)}   # footprint (m2) after the simplification above
    for c, kind in INFO_COLUMNS.items():   # the building's own data, where its source has it (a click on the map shows them)
        if c in b.columns:
            v = b[c]
            if kind == "text":
                v = v.astype(object).where(v.notna(), None)
                if c == "use_class":
                    v = v.where(v != "unknown", None)
                cols[c] = v.to_numpy()
            else:
                x = pd.to_numeric(v, errors="coerce")
                if x.notna().any():
                    cols[c] = np.round(x.to_numpy(), 1 if kind == "float" else 0)
    if cell_values is not None:
        own = cell_values.reindex(cells)
        cols.update({c: np.round(own[c].to_numpy(float), 1) for c in own.columns})
    return gpd.GeoDataFrame(cols, geometry=b.geometry.to_numpy(), crs=4326)


def grouped_table(table: gpd.GeoDataFrame, res: int = 11, group_res: int = 10) -> gpd.GeoDataFrame:
    """The buildings of `building_table` grouped into rectangles for the zooms where single footprints are too many: one rectangle per H3 cell of resolution `group_res`
    (the box around its buildings), with their summed footprint `area_m2`, the footprint-weighted `height_m`, the number `n` of buildings and `h3_<res>` of the largest one
    (the cell whose value colours the rectangle, as it colours a footprint)."""
    import h3
    from shapely.geometry import box

    col = f"h3_{res}"
    b = table.geometry.bounds
    key = np.array([h3.cell_to_parent(c, group_res) for c in table[col]])
    t = pd.DataFrame({"key": key, "minx": b.minx.to_numpy(), "miny": b.miny.to_numpy(), "maxx": b.maxx.to_numpy(), "maxy": b.maxy.to_numpy(), "area": table["area_m2"].to_numpy(float),
                      "h": table["height_m"].to_numpy(float), col: table[col].to_numpy()})
    t["ha"] = t["h"] * t["area"]
    big = t.sort_values("area", ascending=False).drop_duplicates("key").set_index("key")[col]
    g = t.groupby("key").agg(minx=("minx", "min"), miny=("miny", "min"), maxx=("maxx", "max"), maxy=("maxy", "max"), area=("area", "sum"), ha=("ha", "sum"), n=("area", "size"))
    out = pd.DataFrame({"bid": np.arange(1, len(g) + 1, dtype=np.int64), "height_m": np.round(g["ha"] / g["area"].where(g["area"] > 0, 1)).astype(np.int16).to_numpy(),
                        col: big.reindex(g.index).to_numpy(), "area_m2": np.round(g["area"]).astype(np.int64).to_numpy(), "n": g["n"].astype(np.int32).to_numpy()})
    extra = [c for c in table.columns if c not in ("bid", "height_m", "area_m2", col, "geometry", *INFO_COLUMNS)]
    if extra:   # the cell values of the largest building
        largest = table.assign(key=key).sort_values("area_m2", ascending=False).drop_duplicates("key").set_index("key")
        for c in extra:
            out[c] = largest[c].reindex(g.index).to_numpy()
    geoms = [box(a, b_, c, d) for a, b_, c, d in zip(g.minx, g.miny, g.maxx, g.maxy)]
    return gpd.GeoDataFrame(out, geometry=geoms, crs=4326)


def write_building_tiles(buildings: gpd.GeoDataFrame, out_dir: Union[str, Path], res: int = 11, min_zoom: int = 14, max_zoom: int = 15, group_zooms: tuple = (12, 13),
                         cell_values: Optional[pd.DataFrame] = None) -> Path:
    """Write `<out_dir>/buildings.pmtiles` from footprints (`geometry`, `height_m`) and, for the zooms in `group_zooms` (None: no file), `<out_dir>/buildings_lo.pmtiles`
    (layer `buildings_lo`: the footprints grouped in rectangles, see `grouped_table`); returns the path of the first."""
    from .pmtiles import generate_pmtiles_from_geoparquet

    t = building_table(buildings, res, cell_values=cell_values)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as d:
        src = Path(d) / "buildings.parquet"
        t.to_parquet(src)
        main = generate_pmtiles_from_geoparquet(src, out / "buildings.pmtiles", "buildings", min_zoom=min_zoom, max_zoom=max_zoom)
        if group_zooms:
            lo = Path(d) / "buildings_lo.parquet"
            grouped_table(t, res).to_parquet(lo)
            generate_pmtiles_from_geoparquet(lo, out / "buildings_lo.pmtiles", "buildings_lo", min_zoom=group_zooms[0], max_zoom=group_zooms[1])
        return main
