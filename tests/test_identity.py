"""The moved functions give the same output as the old ``geohierarchy.maps`` ones (skipped once those are gone)."""
from __future__ import annotations

import hashlib
import importlib
import itertools
import os
import re
from pathlib import Path

import branca.element
import geopandas as gpd
import h3
import numpy as np
import pandas as pd
import polars as pl
import pytest
from geohierarchy.aggregation import Sum
from geohierarchy.core import GeoHierarchy
from shapely.geometry import LineString, Point, Polygon, box

pytest.importorskip("geohierarchy.maps")

OLD = {"render": "geohierarchy.maps.folium.render", "maplibre": "geohierarchy.maps.maplibre.render",
       "general": "geohierarchy.maps.general_map", "basemap": "geohierarchy.maps.basemap", "buildings": "geohierarchy.maps.buildings",
       "units": "geohierarchy.maps.unit_tiles", "fast": "geohierarchy.maps.folium.fast_tiles", "levels": "geohierarchy.maps.folium.tiles",
       "header": "geohierarchy.maps.maplibre.pmtiles_meta", "panel": "geohierarchy.maps.maplibre.layer_panel"}
NEW = {"render": "fancymaps.map.hierarchy", "maplibre": "fancymaps.map.maplibre", "general": "fancymaps.map.general",
       "basemap": "fancymaps.basemap", "buildings": "fancymaps.tiles.buildings", "units": "fancymaps.tiles.units",
       "fast": "fancymaps.tiles.pmtiles", "levels": "fancymaps.tiles.levels", "header": "fancymaps.tiles.header",
       "panel": "fancymaps.map.maplibre.layer_panel"}


def _mod(names, key):
    return importlib.import_module(names[key])


@pytest.fixture(autouse=True)
def fixed_ids(monkeypatch):
    """Makes folium element ids repeatable; call the fixture value to restart them."""
    state = {"n": itertools.count()}
    monkeypatch.setattr(branca.element, "urandom", lambda k: next(state["n"]).to_bytes(k, "big"))

    def reset():
        state["n"] = itertools.count()

    return reset


def digest(path, strip=()):
    """Digest of a written file; legend ids differ in every run. ``strip`` removes parts the new package no longer writes."""
    data = path.read_bytes()
    for part in strip:
        data = data.replace(part.encode(), b"")
    if path.suffix == ".html":
        data = re.sub(rb"(legend-container-)\d+", rb"\1N", data)
    return hashlib.sha256(data).hexdigest()


def both(reset, tmp_path, run, strip=()):
    """Runs ``run(names, folder)`` for the old and the new package and returns both file digests and results."""
    out = []
    for tag, names in (("old", OLD), ("new", NEW)):
        d = tmp_path / tag
        d.mkdir()
        reset()
        cwd = os.getcwd()
        os.chdir(d)
        try:
            result = run(names, d)
        finally:
            os.chdir(cwd)
        files = {str(p.relative_to(d)): digest(p, strip if tag == "old" else ()) for p in sorted(d.rglob("*")) if p.is_file()}
        out.append((files, result))
    return out


def assert_same(reset, tmp_path, run, min_files=1, strip=()):
    (old_files, old), (new_files, new) = both(reset, tmp_path, run, strip)
    assert sorted(old_files) == sorted(new_files)
    assert len(old_files) >= min_files
    assert [f for f in old_files if old_files[f] != new_files[f]] == []
    assert old == new


def cells_gdf(res=8, n=3):
    center = h3.latlng_to_cell(40.0, -3.7, res)
    cells = sorted(h3.grid_disk(center, n))
    geoms = [Polygon([(lo, la) for la, lo in h3.cell_to_boundary(c)]) for c in cells]
    k = len(cells)
    return gpd.GeoDataFrame({"h3_cell": cells, "population": np.arange(k, dtype=float), "score": np.linspace(0, 100, k)},
                            geometry=geoms, crs=4326)


def hierarchy():
    gh = GeoHierarchy(crs="EPSG:4326")
    squares = [box(-3.75 + i * 0.05, 39.97 + j * 0.03, -3.70 + i * 0.05, 40.0 + j * 0.03) for i in range(2) for j in range(2)]
    districts = gpd.GeoDataFrame({"gid": list("abcd"), "population": [10.0, 20, 30, 40], "score": [5.0, 30, 60, 90]},
                                 geometry=squares, crs=4326)
    gh.add_level("district", districts, id_col="gid", agg=Sum())
    cells = cells_gdf()
    gh.add_level("h3_8", cells, id_col="h3_cell", agg=Sum())
    return gh


def built(names, tiles, **kwargs):
    render = _mod(names, "render")
    hmap = render.HierarchyMap(hierarchy(), tiles_dir=tiles, **kwargs)
    style = importlib.import_module(render.ColorSpec.__module__).ColorSpec
    for level in hmap.levels:
        hmap.configure_level(level, style=style(column="score", cmap="viridis"), popup_fields=["population", "score"])
    return hmap.build()


@pytest.mark.parametrize("xyz", [False, True])
def test_single_map(fixed_ids, tmp_path, xyz):
    def run(names, d):
        hmap = built(names, "tiles", extract_xyz=xyz)
        hmap.save("folium.html")
        hmap.save_maplibre("maplibre.html", title="T")
        return None

    assert_same(fixed_ids, tmp_path, run, 3)


def test_multi_map(fixed_ids, tmp_path):
    def run(names, d):
        render = _mod(names, "render")
        a, b = built(names, "tiles/a"), built(names, "tiles/b")
        c = built(names, "tiles/c")
        multi = render.MultiHierarchyMap({"hexagons": a, "special": b}, overlay_hierarchy_maps={"streets": c},
                                         overlay_show={"streets": False})
        multi.save("folium.html")
        multi.save_maplibre("plain.html")
        _mod(names, "maplibre").save_multi_maplibre(
            multi, "full.html", radius_field_domains={"score": (0, 100)}, opacity_field_domains={"population": (0, 40)},
            circle_fields=["score"], opacity_fields=["population"], default_circle_field="score",
            field_labels={"score": "Score"}, radius_field_domains_by_res={8: {"score": (0, 50)}},
            circle_zoom_bands={8: (0, 20)}, special_group_levels=["district", "h3_8"],
            special_group_level_labels={"district": "Districts"}, special_group_fallback_level="district")

    # the route editor moved to transitLOS: compare without it
    editor = importlib.import_module("geohierarchy.maps.maplibre.render.route_draw")._route_draw_html_js()
    assert_same(fixed_ids, tmp_path, run, 6, strip=editor)


def _inputs():
    aoi = gpd.GeoDataFrame(geometry=[box(-3.8, 39.9, -3.6, 40.1)], crs=4326)
    polys = cells_gdf(n=1)
    lines = gpd.GeoDataFrame({"score": [1.0, 2.0]}, geometry=[LineString([(-3.7, 40), (-3.69, 40.01)]),
                                                              LineString([(-3.71, 40), (-3.7, 40.02)])], crs=4326)
    pts = gpd.GeoDataFrame({"score": [1.0, 3.0], "people": [5.0, 50.0]}, geometry=[Point(-3.7, 40), Point(-3.69, 40)], crs=4326)
    pois = gpd.GeoDataFrame({"name": ["a", None, "c"], "type": ["school", "park", "park"], "icon": ["S", "P", None], "n": [1, 2, 3]},
                            geometry=[Point(-3.7, 40), box(-3.69, 40, -3.68, 40.01), LineString([(-3.7, 40), (-3.6, 40)])], crs=4326)
    return aoi, polys, lines, pts, pois


@pytest.mark.parametrize("kwargs", [
    {"column": "score", "cmap": "viridis", "size_column": "people"},
    {"color": "red", "size_column": "people", "cluster_pois": False},
    {"column": "score", "cmap": "magma", "vmin": 0, "vmax": 10, "poi_color": "green"},
    {},
])
def test_general_map(fixed_ids, tmp_path, kwargs):
    aoi, polys, lines, pts, pois = _inputs()

    def run(names, d):
        m = _mod(names, "general").general_map(aoi=aoi, gdfs=[polys, lines, pts], pois=pois, poi_column="type",
                                               poi_icon_column="icon", **kwargs)
        m.save("map.html")

    assert_same(fixed_ids, tmp_path, run)


def test_general_map_polars_and_aoi_only(fixed_ids, tmp_path):
    aoi, polys, _, _, _ = _inputs()

    def run(names, d):
        fn = _mod(names, "general").general_map
        fn(aoi=aoi).save("aoi.html")
        wkb = pl.DataFrame({"geometry": polys.geometry.to_wkb().tolist(), "v": polys["score"].tolist()})
        fn(gdfs=wkb, column="v", cmap="viridis").save("wkb.html")

    assert_same(fixed_ids, tmp_path, run, 2)


def test_basemap_and_scripts(fixed_ids, tmp_path):
    def run(names, d):
        import folium

        base = _mod(names, "basemap")
        m = folium.Map(tiles=None)
        base.add_basemap(m, "dark")
        m.save("map.html")
        ml = _mod(names, "maplibre")
        return (base.BASEMAP_STYLES, base.ATTRIBUTION, ml._custom_select_js(), ml.BASEMAP_STYLES,
                _mod(names, "panel").layer_panel_script())

    assert_same(fixed_ids, tmp_path, run)


def test_buildings_and_tiles(fixed_ids, tmp_path):
    rng = np.random.default_rng(1)
    geoms = [box(x, y, x + 0.0002, y + 0.0001) for x, y in zip(-3.7 + rng.random(40) * 0.01, 40 + rng.random(40) * 0.01)]
    b = gpd.GeoDataFrame({"height_m": rng.integers(0, 20, 40).astype(float), "use_class": ["home", "unknown"] * 20,
                          "floors_above": [2] * 40, "population_day": rng.random(40)}, geometry=geoms, crs=4326)

    def run(names, d):
        mod = _mod(names, "buildings")
        t = mod.building_table(b)
        main = mod.write_building_tiles(b, "out")
        fast = _mod(names, "fast")
        t.to_parquet("t.parquet")
        fast.generate_pmtiles_from_geoparquet("t.parquet", "t.pmtiles", "x", max_zoom=12)
        header = _mod(names, "header")
        return (str(main), pd.DataFrame(t.drop(columns="geometry")).to_json(), mod.grouped_table(t).to_json(),
                header.read_header("t.pmtiles"), header.lazy_source("u", "t.pmtiles", 11))

    assert_same(fixed_ids, tmp_path, run, 4)


def test_unit_writers(fixed_ids, tmp_path):
    cells = cells_gdf(n=1)

    def run(names, d):
        writers = _mod(names, "units").make_writers(
            ["u1", "u2"], h3=lambda u, r, circles: cells if u == "u1" else None,
            census=lambda u, level: cells, h3_resolutions=(8,))
        for (kind, level), writer in writers.items():
            writer(level, "h3_cell", ["score"], 8, 10, Path("tiles") / kind)
        return sorted(writers)

    assert_same(fixed_ids, tmp_path, run, 4)


@pytest.mark.parametrize("threshold", [10, 10_000])
def test_level_tiles(fixed_ids, tmp_path, monkeypatch, threshold):
    for names in (OLD, NEW):
        monkeypatch.setattr(_mod(names, "levels"), "H3_CHUNK_ROW_THRESHOLD", threshold)
    gdf = cells_gdf(res=9, n=4)

    def run(names, d):
        levels = _mod(names, "levels")
        levels.write_level_tiles(gdf, "lvl", "tiles", 10, 12, "h3_cell", ["score"])
        levels.write_level_zoom_tiles(gdf, "one", "single", 11, ["score"])

    assert_same(fixed_ids, tmp_path, run)


def test_celltable(fixed_ids, tmp_path):
    ids = np.array([h3.str_to_int(c) for c in h3.grid_disk(h3.latlng_to_cell(40.0, -3.7, 9), 6)], np.uint64)
    OLD["celltable"], NEW["celltable"] = "geohierarchy.maps.celltable", "fancymaps.sampling.celltable"

    def run(names, d):
        table = _mod(names, "celltable")
        values = np.linspace(0, 5000, len(ids))
        values[0] = np.nan
        index = table.write("cells", ids, {"v": values}, 6, names={"n": ["a", None] * (len(ids) // 2) + ["b"] * (len(ids) % 2)})
        return index, table.JS.read_text()

    assert_same(fixed_ids, tmp_path, run, 2)


@pytest.mark.parametrize("name", ["sample_db.js"])
def test_sample_store_script_is_unchanged(name):
    import fancymaps
    import geohierarchy

    old = Path(geohierarchy.__file__).parent / "maps" / "sampledb" / name
    assert (Path(fancymaps.__file__).parent / "frontend" / "sampledb.js").read_bytes() == old.read_bytes()
