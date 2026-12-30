"""Relief, depth, line styles, backgrounds and legends of fancymaps.Map: the Python options and a page in a browser.

The elevation and imagery tiles are one made picture, so only the two libraries come from the web.
"""
from __future__ import annotations

import io

import geopandas as gpd
import numpy as np
import pytest
from PIL import Image
from shapely.geometry import LineString, Point

import fancymaps as fm
from fancymaps.map.simple import DECK, MAPLIBRE
from test_map_page import ARGS, EMPTY, library, shot

sync_api = pytest.importorskip("playwright.sync_api")
ROAD = LineString([(-71.11, 42.372), (-71.106, 42.374), (-71.102, 42.372)])
IMAGERY = "https://tiles.invalid/{z}/{x}/{y}.png"


def table(geometry, **columns) -> gpd.GeoDataFrame:
    return gpd.GeoDataFrame(columns, geometry=list(geometry), crs=4326)


POINTS = table([Point(-71.108, 42.373), Point(-71.104, 42.373)], depth=[10.0, 15000.0], mag=[1.0, 4.0], rate=[1.0, 2.0])


def test_depth_per_vertex_and_from_z():
    lines = fm.Lines(table([ROAD], d=[[10, 20, 30]]), depth="d", depth_unit="km", name="L")
    z = [c[2] for c in lines.geojson()["features"][0]["geometry"]["coordinates"]]
    assert z == [10000, 20000, 30000] and lines.popup == ["depth_top_m", "depth_bottom_m"]
    road_z = LineString([(x, y, d) for (x, y), d in zip(ROAD.coords, (5, 6, 7))])
    assert fm.Lines(table([road_z]), z_is_depth=True).depths_m().tolist() == [5, 6, 7]
    plane = fm.Surface3D(table([road_z]), z_is_depth=True, dip=60, bottom=50)
    ring = plane.geojson()["features"][0]["geometry"]["coordinates"][0]
    assert [p[2] for p in ring[:3]] == [5, 6, 7] and ring[3][2] == 50


@pytest.mark.parametrize("make, message", [
    (lambda: fm.Lines(table([ROAD], d=[[10, 20]]), depth="d"), "3 vertices"),
    (lambda: fm.Lines(table([ROAD]), z_is_depth=True), "needs Z"),
    (lambda: fm.Points(POINTS, depth="depth", depth_from="moon"), "depth_from"),
    (lambda: fm.Points(POINTS, drop_lines=True), "drop_lines"),
    (lambda: fm.Points(POINTS, size="mag", size_scale="log"), "size_scale"),
    (lambda: fm.Lines(table([ROAD]), width_unit="km"), "width_unit"),
    (lambda: fm.Lines(table([ROAD]), dash=(1,)), "dash"),
    (lambda: fm.Lines(table([ROAD]), symbol="star"), "symbol"),
    (lambda: fm.Lines(table([ROAD], side=["up"]), symbol="tick", symbol_side="side"), "nothing"),
    (lambda: fm.Lines(table([ROAD], d=[1.0]), depth="d", symbol="arrow"), "on the ground"),
    (lambda: fm.Surface3D(table([ROAD]), dip=60, bottom=9, fade_from=1), "fade="),
    (lambda: fm.Surface3D(table([ROAD], u=[1]), dip=60, bottom=9, fade="u"), "true, false"),
    (lambda: fm.Arrows(POINTS, bearing="mag", head_max_m=0), "head_max_m"),
    (lambda: fm.TileBasemap("x", IMAGERY, ""), "attribution"),
    (lambda: fm.Map(basemaps=["moon"]), "TileBasemap"),
])
def test_wrong_options(make, message):
    with pytest.raises(ValueError, match=message):
        make()


def test_arrow_heads_grow_beyond_six_metres():
    one = POINTS.iloc[:1]
    small = fm.Arrows(one, bearing="mag", length_m=5000).table.to_crs(32619).total_bounds
    large = fm.Arrows(one, bearing="mag", length_m=5000, head_max_m=float("inf")).table.to_crs(32619).total_bounds
    assert large[2] - large[0] > (small[2] - small[0]) + 500


def test_sizes_and_shared_scale():
    points = fm.Points(POINTS, size="mag", size_range=(2, 10), size_scale="linear")
    assert [f["properties"]["_radius"] for f in points.geojson()["features"]] == [2, 10]
    assert points.legend_items()[-1]["type"] == "circles"
    scale = fm.ColorBy("rate")
    a, b = fm.Points(POINTS.iloc[:1], name="A", color=scale), fm.Points(POINTS.iloc[1:], name="B", color=scale)
    m = fm.Map().add(a, b)
    items = m._panels()[0].items
    assert scale.spec()["domain"] == pytest.approx([1.02, 1.98])
    assert len(items) == 1 and items[0]["layers"] == ["fm:A", "fm:A-3d", "fm:B", "fm:B-3d"]


def test_default_map_has_no_extras():
    m = fm.Map().add(fm.Lines(table([ROAD])))
    config = m._config(m._panels())
    assert len(config["basemaps"]) == 4 and "hillshade" not in config
    assert "F.relief = F.relief" not in m.to_html()


def make_map() -> fm.Map:
    road = table([ROAD], d=[[50, 400, 50]], side=["left"], unsure=[True])
    m = fm.Map(basemap=EMPTY, center=(-71.106, 42.373), zoom=14, three_d=True, terrain=True, hillshade=True,
               basemaps=["satellite", fm.TileBasemap("Mine", IMAGERY, "Made by a test", gray=True)])
    m.add(fm.Raster(np.arange(100.0).reshape(10, 10), bounds=(-71.11, 42.37, -71.102, 42.375), name="Index", opacity_slider=True),
          fm.Lines(road, depth="d", name="Tunnel", dash=(2, 2), width=20, width_unit="m"),
          fm.Surface3D(road, dip=60, bottom=600, name="Plane", fade="unsure", fade_from=200, edge_width=3, edge_opacity=0.5),
          fm.Points(POINTS, depth="depth", size="mag", drop_lines=True, name="Holes"),
          fm.Lines(road, name="Teeth", symbol="triangle", symbol_side="side", color="#c0392b"),
          fm.Lines(road, name="Dashes", dash=(3, 1), symbol="arrow"))
    return m.add(fm.Section(width_m=200)).controls()


@pytest.fixture(scope="module")
def page(tmp_path_factory):
    urls = (f"{MAPLIBRE}.js", f"{MAPLIBRE}.css", DECK)
    libraries = {url: library(url) for url in urls}
    buffer = io.BytesIO()
    Image.new("RGB", (256, 256), (132, 0, 0)).save(buffer, "PNG")   # 1024 m everywhere
    html = make_map().save(tmp_path_factory.mktemp("map3d") / "map.html")
    with sync_api.sync_playwright() as p:
        browser = p.chromium.launch(args=ARGS)
        tab = browser.new_page(viewport={"width": 1280, "height": 800})
        errors: list = []
        tab.on("pageerror", lambda e: errors.append(str(e)))
        tab.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        def serve(url: str, body: bytes, kind: str) -> None:
            tab.route(url, lambda route: route.fulfill(body=body, content_type=kind, headers={"Access-Control-Allow-Origin": "*"}))

        for url, body in libraries.items():
            serve(url, body, "text/css" if url.endswith("css") else "text/javascript")
        for pattern in ("**/terrarium/**", "https://tiles.invalid/**", "**/World_Imagery/**"):
            serve(pattern, buffer.getvalue(), "image/png")
        tab.goto(html.as_uri())
        tab.wait_for_function("window.fancymap && window.fancymap.map", timeout=30000)
        tab.evaluate("window.fancymap.ready")
        tab.wait_for_timeout(3000)
        yield tab
        assert not errors, errors
        browser.close()


DECK_IDS = "fancymap.map._controls.find((c) => c._props && c._props.layers)._props.layers.map((l) => l.id)"


def test_relief_depth_and_symbols(page):
    assert page.evaluate("!!fancymap.map.getTerrain()") and page.evaluate("!!fancymap.map.getLayer('fm-hillshade')")
    ids = page.evaluate(DECK_IDS)
    assert {"fm-deep:Tunnel", "fm-deep:Plane", "fm-deep:Plane-edge", "fm-deep:Holes", "fm-deep:Holes-drop"} <= set(ids)
    assert page.evaluate("fancymap.map.getLayer('fm:Teeth-sym').type") == "symbol"
    text = page.inner_text(".fm-legend-box")
    assert "0.01–15 km" in text and "50–400 m" in text and "k m" not in text
    renders = page.evaluate("FancyMaps.below.state.version")
    page.wait_for_timeout(1500)
    assert page.evaluate("FancyMaps.below.state.version") == renders   # no redraw loop at rest
    shot(page, "map_relief.png")
    page.evaluate("fancymap.setVisible('Teeth', false)")
    assert page.evaluate("fancymap.map.getLayoutProperty('fm:Teeth-sym', 'visibility')") == "none"
    page.evaluate("fancymap.setVisible('Teeth', true)")


def test_switches_and_backgrounds(page):
    page.click("[data-role=button].fm-btn")
    page.uncheck("[data-role=hillshade]")
    assert page.evaluate("fancymap.map.getLayoutProperty('fm-hillshade', 'visibility')") == "none"
    page.fill("[data-role=raster0]", "20")
    assert page.evaluate("fancymap.map.getPaintProperty('fm:Index', 'raster-opacity')") == 0.2
    page.fill("[data-role=exaggeration]", "0")
    assert page.evaluate("fancymap.map.getTerrain().exaggeration") == 0
    for key in ("satellite", "Mine"):
        page.select_option("[data-role=basemap]", key)
        page.wait_for_function("fancymap.map.getLayer('base-tiles') && fancymap.map.getLayer('fm:Teeth-sym')")
    assert page.evaluate("fancymap.map.getPaintProperty('base-tiles', 'raster-saturation')") == -1
    page.wait_for_timeout(1000)
    page.click("[data-role=button].fm-btn")
