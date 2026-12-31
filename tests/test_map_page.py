"""A page of fancymaps.Map in a headless browser: views, colours, 3D, depth, section, chart and the page object.

The basemap is an empty local style and the elevation tiles are not asked for; only the two libraries come from the web.
"""
from __future__ import annotations

import json
import os
import urllib.request
from pathlib import Path

import geopandas as gpd
import numpy as np
import pytest
from shapely.geometry import LineString, Point, box

import fancymaps as fm
from fancymaps.map.simple import DECK, MAPLIBRE
from fancymaps.panels import ColumnChart, Section

sync_api = pytest.importorskip("playwright.sync_api")
EMPTY = "data:application/json," + json.dumps({"version": 8, "sources": {}, "layers": []})
ARGS = ["--use-gl=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]


def library(url: str) -> bytes:
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "fancymaps-tests"}), timeout=30) as reply:
            return reply.read()
    except OSError as error:
        pytest.skip(f"the browser libraries cannot be downloaded: {error}")


def make_map() -> fm.Map:
    n = 1200
    lon, lat = -71.11 + (np.arange(n) % 40) * 2e-4, 42.37 + (np.arange(n) // 40) * 2e-4
    table = gpd.GeoDataFrame({"height_m": 3 + np.arange(n) % 30, "use": np.where(np.arange(n) % 2, "shop", "home"),
                              "used": np.arange(n) % 3 == 0, "angle": np.arange(n) % 360},
                             geometry=[box(x, y, x + 1e-4, y + 1e-4) for x, y in zip(lon, lat)], crs=4326)
    holes = gpd.GeoDataFrame({"depth": [20.0, 80.0]}, geometry=[Point(-71.108, 42.372), Point(-71.106, 42.372)], crs=4326)
    top = gpd.GeoDataFrame(geometry=[LineString([(-71.107, 42.369), (-71.107, 42.376)])], crs=4326)
    values = np.arange(400.0).reshape(20, 20)
    scale = fm.ColorBy("height_m", limits=15, unit="m")
    m = fm.Map(basemap=EMPTY, bounds=(-71.111, 42.369, -71.101, 42.376))
    m.add(fm.Buildings(table, name="Houses", color=scale), fm.Raster(values, bounds=(-71.11, 42.37, -71.102, 42.375), name="Index"),
          fm.Points(holes, depth="depth", name="Holes"), fm.Surface3D(top, dip=60, bottom=100, name="Planes"),
          fm.Arrows(table.iloc[:5], bearing="angle", name="Wind"), ColumnChart(), Section(width_m=100))
    m.controls([scale, "use", "used"])
    m.add(fm.View("Heights", color="height_m"), fm.View("Uses", layers=["Houses"], color="use", popup=["use"], info="Kinds"))
    return m


@pytest.fixture(scope="module")
def page(tmp_path_factory):
    libraries = {f"{MAPLIBRE}.js": library(f"{MAPLIBRE}.js"), f"{MAPLIBRE}.css": library(f"{MAPLIBRE}.css"), DECK: library(DECK)}
    html = tmp_path_factory.mktemp("map") / "map.html"
    make_map().save(html)
    with sync_api.sync_playwright() as p:
        browser = p.chromium.launch(args=ARGS)
        tab = browser.new_page(viewport={"width": 1280, "height": 800})
        errors: list = []
        tab.on("pageerror", lambda e: errors.append(str(e)))
        def serve(url: str, body: bytes) -> None:
            kind = "text/css" if url.endswith("css") else "text/javascript"
            tab.route(url, lambda route: route.fulfill(body=body, content_type=kind))

        for url, body in libraries.items():
            serve(url, body)
        tab.goto(html.as_uri())
        tab.wait_for_function("window.fancymap && window.fancymap.map", timeout=30000)
        tab.evaluate("window.fancymap.ready")
        tab.wait_for_timeout(1500)
        yield tab
        assert not errors, errors
        browser.close()


def shot(page, name: str) -> None:
    if os.environ.get("FANCYMAPS_SHOTS"):
        page.screenshot(path=str(Path(os.environ["FANCYMAPS_SHOTS"]) / name))


def test_packed_layer_is_on_the_map(page):
    assert page.evaluate("fancymap.features('Houses').length") == 1200
    assert page.evaluate("fancymap.features('Houses')[1].properties.use") == "shop"


def test_views(page):
    assert page.evaluate("fancymap.views") == ["Heights", "Uses"]
    page.evaluate("fancymap.showView('Uses')")
    assert page.evaluate("fancymap.layers().filter((n) => fancymap.isVisible(n))") == ["Houses"]
    assert page.evaluate("fancymap.getColor('Houses')") == "use"
    assert page.inner_text(".fm-legend-box").count("home") == 1
    page.click("[data-role=button].fm-btn")
    page.click("[data-role=viewInfo]")
    assert page.inner_text("[data-role=viewText]") == "Kinds"
    page.click("[data-role=button].fm-btn")
    page.evaluate("fancymap.showView('Heights')")
    assert page.evaluate("fancymap.isVisible('Holes')")


def test_colour_scales_and_booleans(page):
    page.evaluate("fancymap.setColor('used')")
    text = page.inner_text(".fm-legend-box")
    assert "Yes" in text and "No" in text
    page.evaluate("fancymap.setColor('height_m')")
    assert "Height (m)" in page.inner_text(".fm-legend-box") and "15" in page.inner_text(".fm-legend-box")


def test_chart_follows_the_colour(page):
    page.click("[data-role=chart]")
    assert page.locator("[data-window=chart] rect").count() == 20
    page.select_option("[data-window=chart] select", "cumulative")
    assert "%" in page.inner_text("[data-window=chart]") or page.locator("[data-window=chart] circle").count() == 1
    page.evaluate("fancymap.setColor('use')")
    assert "shop" in page.inner_text("[data-window=chart]")
    page.evaluate("fancymap.setColor('height_m')")
    page.click("[data-window=chart] .fm-window-head button")


def test_three_d_goes_both_ways(page):
    shown = "fancymap.map.getLayoutProperty('fm:Houses-3d', 'visibility')"
    page.click("[data-role=view3d]")
    page.wait_for_timeout(1000)
    assert page.evaluate(shown) == "visible" and page.evaluate("fancymap.map.getPitch()") > 50
    shot(page, "map_3d.png")
    page.click("[data-role=view3d]")
    page.wait_for_timeout(1000)
    assert page.evaluate(shown) == "none" and page.evaluate("fancymap.map.getPitch()") == 0


def test_embedding(page):
    page.evaluate("window.seen = []; ['select', 'view', 'click'].forEach((e) => fancymap.on(e, (d) => seen.push([e, d])))")
    found = page.evaluate("fancymap.selectFeature('Houses', {angle: 3})")
    assert found["height_m"] == 6 and "shop" in page.inner_text(".maplibregl-popup")
    page.evaluate("fancymap.setView({bounds: [-71.11, 42.37, -71.10, 42.374]})")
    view = page.evaluate("fancymap.getView()")
    assert abs(view["center"][0] + 71.105) < 1e-3 and view["bearing"] == view["bearing"]    # not NaN
    page.evaluate("fancymap.clearSelection(); fancymap.setView({center: [-71.105, 42.372], zoom: 16})")
    page.wait_for_timeout(300)
    assert page.evaluate("fancymap.getView().zoom") == 16
    assert {"select", "view"} <= set(page.evaluate("seen.map((s) => s[0])"))
    page.evaluate("fancymap.addPanel({id: 'mine', title: 'Mine', content: '<p>hello</p>'})")
    assert "hello" in page.inner_text("[data-window=mine]")
    page.evaluate("fancymap.removePanel('mine')")
    assert page.locator("[data-window=mine]").count() == 0


def test_section_shows_what_is_near_the_line(page):
    page.evaluate("fancymap.setView({center: [-71.107, 42.372], zoom: 16}); fancymap.clearSelection()")
    page.click("[data-role=section]")
    at = [page.evaluate(f"(() => {{ const p = fancymap.map.project([{lon}, 42.372]); return [p.x, p.y]; }})()") for lon in (-71.109, -71.105)]
    for x, y in at:
        page.mouse.click(x, y)
        page.wait_for_timeout(300)
    body = page.locator("[data-window=section] svg")
    assert body.locator("circle").count() == 2 and body.locator("rect").count() > 5 and body.locator("polyline").count() >= 1
    shot(page, "map_section.png")
    page.click("[data-role=section]")


def test_section_geometry(page):
    found = page.evaluate("""() => { const f = FancyMaps.sectionFrame([0, 0], [0.01, 0]);
      return FancyMaps.sectionCrossings(f, [[0.005, -0.001, 0], [0.005, 0.001, 100]]); }""")
    assert round(found[0]["s"]) == 557 and found[0]["z"] == 50


def test_page_object_and_controls_stay_in_step(page):
    page.evaluate("fancymap.showView('Heights'); fancymap.setVisible('Holes', false); fancymap.setColor('use')")
    assert not page.evaluate("fancymap.isVisible('Holes')")
    assert page.evaluate("fancymap.getColor()") == "use" and not page.evaluate("fancymap.isVisible('Holes')")
    page.evaluate("fancymap.setVisible('Holes', true)")


def test_a_click_below_the_ground_and_arrows_in_dark(page):
    page.evaluate("fancymap.clearSelection(); fancymap.setView({center: [-71.108, 42.372], zoom: 18, pitch: 0})")
    page.wait_for_timeout(800)
    x, y = page.evaluate("(() => { const p = fancymap.map.project([-71.108, 42.372]); return [p.x, p.y]; })()")
    page.mouse.click(x, y)
    page.wait_for_timeout(800)
    assert "Holes" in page.inner_text(".maplibregl-popup") and "20 m" in page.inner_text(".maplibregl-popup")
    page.click("[data-role=dark]")
    page.wait_for_timeout(1500)
    assert page.evaluate("fancymap.map.getPaintProperty('fm:Wind', 'line-color')") == "rgb(255,255,255)"
    page.click("[data-role=dark]")


def test_chart_and_section_text_is_readable(page):
    page.evaluate("fancymap.setColor('height_m')")
    page.click("[data-role=chart]")
    size = """(q) => { const s = document.querySelector(q);
      return parseFloat(getComputedStyle(s).fontSize) * s.getBoundingClientRect().width / s.viewBox.baseVal.width; }"""
    assert page.evaluate(size, "[data-window=chart] svg") >= 11
    page.click("[data-window=chart] .fm-window-head button")


def test_dark_switches_the_basemap_while_tiles_load(page):
    page.evaluate("window.asked = []; window.was = FancyMaps.basemap.set; FancyMaps.basemap.set = (m, k) => asked.push(k);"
                  "window.loaded = fancymap.map.isStyleLoaded; fancymap.map.isStyleLoaded = () => false; 0")
    page.click("[data-role=dark]")
    page.wait_for_timeout(200)
    assert page.evaluate("asked") == ["dark"]
    page.click("[data-role=dark]")
    page.evaluate("FancyMaps.basemap.set = was; fancymap.map.isStyleLoaded = loaded; 0")


def test_an_empty_map_takes_panels_and_views_of_the_camera(page, tmp_path):
    path = fm.Map(basemap=EMPTY).save(tmp_path / "empty.html")
    tab = page.context.browser.new_page()
    errors: list = []
    tab.on("pageerror", lambda e: errors.append(str(e)))
    for url in (f"{MAPLIBRE}.js", f"{MAPLIBRE}.css"):
        body = library(url)
        kind = "text/css" if url.endswith("css") else "text/javascript"
        tab.route(url, lambda route, body=None, kind=kind, data=body: route.fulfill(body=data, content_type=kind))
    tab.goto(path.as_uri())
    tab.evaluate("window.fancymap.ready.then(() => { fancymap.addPanel({title: 'Side', content: 'text'}); fancymap.setThreeD(true); })")
    tab.wait_for_timeout(1000)
    assert "Side" in tab.inner_text(".fm-window") and tab.evaluate("fancymap.map.getPitch()") > 50 and not errors
    tab.close()
