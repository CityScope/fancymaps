"""Unknown depths, flat rasters, info and hidden layers, fixed colours, popup bars, widgets and their page."""
from __future__ import annotations

import json
import warnings

import geopandas as gpd
import numpy as np
import pytest
from shapely.geometry import LineString, Point, Polygon, box

import fancymaps as fm
from fancymaps.map.simple import DECK, MAPLIBRE

from test_map_page import ARGS, EMPTY, library


def config(page: str) -> dict:
    return json.loads(page.split("window.__fancymap=", 1)[1].split(";</script>", 1)[0])


def points(depths):
    return gpd.GeoDataFrame({"d": depths}, geometry=[Point(-71.11 + i * 0.001, 42.37) for i in range(len(depths))], crs=4326)


def blocks():
    return gpd.GeoDataFrame({"use": ["home", "shop"], "floors": [2, 7], "odds": [{"low": 0.7, "high": 0.3}, {"low": np.nan, "high": 1.0}]},
                            geometry=[box(-71.11, 42.37, -71.109, 42.371), box(-71.108, 42.37, -71.107, 42.371)], crs=4326)


def test_features_without_depth_are_left_out():
    with pytest.warns(UserWarning, match="2 of 4") as caught:
        layer = fm.Points(points([10.0, None, 30.0, np.nan]), depth="d", name="H")
    assert len(caught) == 1 and layer.depths_m().tolist() == [10, 30]
    line = [(-71.11, 42.37), (-71.10, 42.37)]
    lines = gpd.GeoDataFrame({"d": [[5.0, 6.0], None]}, geometry=[LineString(line)] * 2, crs=4326)
    with pytest.warns(UserWarning, match="1 of 2"):
        assert len(fm.Lines(lines, depth="d").table) == 1
    with pytest.raises(ValueError, match="no depth"):
        fm.Lines(lines.iloc[:1].assign(d=[[5.0, None]]), depth="d")
    tops = gpd.GeoDataFrame({"dip": [45.0, None], "low": [100.0, 100.0]}, geometry=[LineString(line)] * 2, crs=4326)
    with pytest.warns(UserWarning, match="1 of 2"):
        assert len(fm.Surface3D(tops, dip="dip", bottom="low").table) == 1
    flat = gpd.GeoDataFrame(geometry=[Polygon([(0, 0, 1), (1, 0, 1), (1, 1, 2)]),
                                      Polygon([(0, 0, np.nan), (1, 0, np.nan), (1, 1, np.nan)])], crs=4326)
    with pytest.warns(UserWarning, match="1 of 2"):
        assert len(fm.Surface3D(flat).table) == 1


def test_layers_left_empty_still_make_a_page():
    line = gpd.GeoDataFrame({"low": [None]}, geometry=[LineString([(-71.11, 42.37), (-71.10, 42.37)])], crs=4326)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        m = fm.Map().add(fm.Points(points([None]), depth="d"), fm.Surface3D(line, dip=45, bottom="low", bands=3))
    assert "deck.gl@" in m.to_html()


@pytest.mark.parametrize("values", [np.full((5, 5), 3.0), np.full((5, 5), 1e9) + np.eye(5) * 1e-7,
                                    np.full((5, 5), np.nan), np.zeros((5, 5))])
def test_constant_rasters(values):
    raster = fm.Raster(values, bounds=(0, 0, 1, 1))
    item = raster.legend_items()[0]
    pixels = raster.image.shape[0] * raster.image.shape[1]
    assert sum(item["hist"]) == (pixels if np.isfinite(values).all() else 0)
    assert len(set(map(tuple, raster.image.reshape(-1, 4)))) == 1


def test_info_hidden_and_fixed_colours():
    values = np.arange(16.0).reshape(4, 4)
    m = fm.Map().add(fm.Raster(values, bounds=(-71.11, 42.37, -71.10, 42.38), name="Grid", opacity=0.4, info="About the grid", visible=False),
                     fm.Polygons(blocks(), name="B", info="About the blocks"))
    cfg = config(m.to_html())
    controls = next(p for p in cfg["panels"] if p["name"] == "controls")
    assert controls["opacity"] == 0.4 and controls["shapes"][0]["on"] is False and controls["shapes"][0]["info"] == "About the grid"
    assert controls["overlays"][0]["info"] == "About the blocks" and cfg["layers"][0]["visible"] is False
    assert {"About the grid", "About the blocks"} <= set(m.own_texts())
    m.add(fm.View("all"), fm.View("plain", color={"B": "#888888"}))
    views = next(p for p in config(m.to_html())["panels"] if p["name"] == "controls")["views"]
    assert views[0]["visible"] == ["B"] and views[1]["color"] == {"B": "#888888"}
    with pytest.raises(ValueError, match="one colour"):
        fm.Map().add(fm.Raster(values, bounds=(0, 0, 1, 1), name="G"), fm.View("x", color="#888888")).to_html()


def test_popup_dicts_and_all_columns():
    layer = fm.Polygons(blocks(), popup=["odds"], popup_all=True, name="B")
    spec = layer.spec()
    assert spec["rest"] == ["use", "floors"]
    assert spec["data"]["features"][1]["properties"]["odds"] == {"low": None, "high": 1.0}
    assert spec["data"]["features"][0]["properties"]["floors"] == 2
    assert "rest" not in fm.Polygons(blocks(), popup=["use"]).spec()
    with pytest.raises(ValueError):
        fm.Polygons(blocks(), popup=fm.Popup(), popup_all=True)


def test_slider_starts_at_a_given_opacity():
    def slider(layer) -> float:
        cfg = config(fm.Map().add(layer).controls().to_html())
        return next(p for p in cfg["panels"] if p["name"] == "controls")["opacity"]

    assert slider(fm.Polygons(blocks(), opacity=0.4)) == 0.4
    assert slider(fm.Polygons(blocks())) == slider(fm.Arrows(blocks().assign(a=0.0), bearing="a")) == 0.7
    assert slider(fm.Arrows(blocks().assign(a=0.0), bearing="a", opacity=0.3)) == 0.3


def test_matcher_of_a_raster_file(tmp_path, monkeypatch):
    rasterio = pytest.importorskip("rasterio")
    from rasterio.transform import from_bounds

    path = tmp_path / "c.tif"
    with rasterio.open(path, "w", driver="GTiff", height=2, width=2, count=1, dtype="int16", crs="EPSG:4326", nodata=-1,
                       transform=from_bounds(-71.11, 42.37, -71.10, 42.38, 2, 2)) as out:
        out.write(np.array([[[1, 2], [2, -1]]], "int16"))
    said: list = []
    matcher = fm.ClassMatcher(path, ["roof", "tree"], preset={1: "roof"}, title="Clusters", on_confirm=said.append,
                              layers=[fm.Polygons(blocks(), name="B")], basemap="satellite")
    assert matcher.ids == [1, 2] and matcher.colors[1] == fm.SAFE_COLORS[0]
    page = config(matcher.map().to_html())
    assert [la["id"] for la in page["layers"]] == ["B", "cluster"] and page["basemapKey"] == "satellite"
    with pytest.raises(ValueError):
        matcher.confirm()
    matcher.set(2, "tree")
    assert matcher.confirm() == {1: "roof", 2: "tree"} and said == [{1: "roof", 2: "tree"}]
    monkeypatch.setenv(fm.widgets.AUTO_ACCEPT, "1")
    fm.match_classes(path, ["roof"], preset={1: "roof", 2: "roof"}, on_confirm=said.append)
    assert len(said) == 2


def test_area_picker_undo():
    picker = fm.AreaPicker.choose(bbox=(0, 0, 1, 1), auto_accept=True)
    picker.set(gpd.GeoDataFrame(geometry=[box(1, 1, 2, 2)], crs=4326))
    picker.delete()
    picker.undo()
    assert picker.area.total_bounds.tolist() == [1, 1, 2, 2]
    picker.undo()
    picker.undo()
    assert picker.area.total_bounds.tolist() == [0, 0, 1, 1]


def test_widget_boxes_with_the_new_parts():
    pytest.importorskip("anywidget")
    matcher = fm.ClassMatcher(np.array([[1, 2], [2, 1]]), ["x", "y"], bounds=(0, 0, 1, 1), title="T", on_confirm=print)
    box_ = matcher.widget()
    assert "T" in box_.children[0].value and box_.children[-1].children[0].description == "Confirm"
    picker = fm.AreaPicker.choose(bbox=(0, 0, 1, 1), auto_accept=True)
    picker.widget()
    picker.delete()
    picker.undo()
    assert len(picker._history) == 0 and picker.area.total_bounds.tolist() == [0, 0, 1, 1]


def fulfil(tab, url: str, body: bytes) -> None:
    kind = "text/css" if url.endswith("css") else "text/javascript"
    tab.route(url, lambda route: route.fulfill(body=body, content_type=kind))


@pytest.fixture(scope="module")
def page(tmp_path_factory):
    sync_api = pytest.importorskip("playwright.sync_api")
    libraries = {url: library(url) for url in (f"{MAPLIBRE}.js", f"{MAPLIBRE}.css", DECK)}
    values = np.arange(16.0).reshape(4, 4)
    m = fm.Map(basemap=EMPTY)
    m.add(fm.Raster(values, bounds=(-71.111, 42.369, -71.106, 42.372), name="Grid", opacity=0.5),
          fm.Polygons(blocks(), name="B", color="use", popup=["odds"], popup_all=True, info="About the blocks"),
          fm.Points(points([1.0, 2.0]), name="Off", visible=False),
          fm.Polygons(blocks(), name="Card", popup=fm.Popup(columns=["odds"], expanded=True), visible=False))
    m.controls({"B": ["use", "floors"]})
    m.add(fm.View("colours"), fm.View("grey", color={"B": "#888888"}))
    html = m.save(tmp_path_factory.mktemp("gaps") / "map.html")
    with sync_api.sync_playwright() as p:
        browser = p.chromium.launch(args=ARGS)
        tab = browser.new_page(viewport={"width": 1280, "height": 800})
        errors: list = []
        tab.on("pageerror", lambda e: errors.append(str(e)))
        for url, body in libraries.items():
            fulfil(tab, url, body)
        tab.goto(html.as_uri())
        tab.evaluate("window.fancymap.ready")
        tab.wait_for_timeout(1500)
        yield tab
        assert not errors, errors
        browser.close()


def paint(tab, layer: str, key: str):
    return tab.evaluate(f"fancymap.map.getPaintProperty('fm:{layer}', '{key}')")


def test_page_hidden_info_and_slider(page):
    assert not page.evaluate("fancymap.isVisible('Off')")
    assert page.evaluate("fancymap.map.getLayoutProperty('fm:Off', 'visibility')") == "none"
    page.click("[data-role=button].fm-btn")
    page.click("[data-about=B]")
    assert page.inner_text("[data-abouttext=B]") == "About the blocks"
    assert paint(page, "Grid", "raster-opacity") == 0.5
    page.eval_on_selector("[data-role=opacity]", "(n) => { n.value = 20; n.dispatchEvent(new Event('input')); }")
    assert paint(page, "Grid", "raster-opacity") == 0.2
    page.check("[data-overlay=Off]")
    assert page.evaluate("fancymap.isVisible('Off')")
    page.click("[data-role=button].fm-btn")


def test_page_one_colour_in_a_view(page):
    column = paint(page, "B", "fill-color")
    page.evaluate("fancymap.showView('grey')")
    assert paint(page, "B", "fill-color") == "#888888"
    assert "home" not in page.inner_text(".fm-legend-box")
    page.evaluate("fancymap.showView('colours')")
    assert paint(page, "B", "fill-color") == column and "home" in page.inner_text(".fm-legend-box")
    page.evaluate("fancymap.showView('grey'); fancymap.setColor('floors', 'B')")
    assert paint(page, "B", "fill-color") != "#888888"


def test_page_popup_bars_and_all_columns(page):
    page.evaluate("fancymap.selectFeature('B', 0)")
    text = page.inner_text(".maplibregl-popup")
    assert "70%" in text and "All columns (2)" in text and "home" not in text
    page.click(".maplibregl-popup summary")
    assert "home" in page.inner_text(".maplibregl-popup")
    page.evaluate("fancymap.clearSelection()")
    x, y = page.evaluate("(() => { const p = fancymap.map.project([-71.1095, 42.3705]); return [p.x, p.y]; })()")
    page.mouse.click(x, y)
    assert "70%" in page.inner_text(".maplibregl-popup")


def test_page_popup_card_bars(page):
    page.evaluate("fancymap.clearSelection(); fancymap.selectFeature('Card', 0)")
    assert "70%" in page.inner_text(".cellPopup .fm-bars")
    page.evaluate("fancymap.clearSelection()")


def test_page_slider_keeps_the_opacity_of_a_vector_layer(page, tmp_path):
    path = fm.Map(basemap=EMPTY).add(fm.Polygons(blocks(), name="B", opacity=0.4)).controls().save(tmp_path / "o.html")
    tab = page.context.browser.new_page()
    for url in (f"{MAPLIBRE}.js", f"{MAPLIBRE}.css"):
        fulfil(tab, url, library(url))
    tab.goto(path.as_uri())
    tab.evaluate("window.fancymap.ready")
    tab.wait_for_timeout(500)
    assert paint(tab, "B", "fill-opacity") == 0.4
    tab.close()


LONG = "structuralSystemProbabilitiesOfTheBuildingAtThisPlace"


@pytest.mark.parametrize("width", [1280, 360])
def test_page_popup_wraps_long_names_and_values(page, tmp_path, width):
    table = blocks().iloc[:1].assign(**{LONG: [{"reinforcedConcreteMomentFrames": 0.6, "MUR": 0.4}], "id": ["a1" * 60],
                                        LONG + "Source": ["overture" * 6]})
    path = fm.Map(basemap=EMPTY).add(fm.Polygons(table, name="B", popup=[LONG, "use"], popup_all=True)).save(tmp_path / "w.html")
    tab = page.context.browser.new_page(viewport={"width": width, "height": 800})
    for url in (f"{MAPLIBRE}.js", f"{MAPLIBRE}.css"):
        fulfil(tab, url, library(url))
    tab.goto(path.as_uri())
    tab.evaluate("window.fancymap.ready")
    tab.evaluate("fancymap.selectFeature('B', 0)")
    tab.wait_for_timeout(600)
    tab.click(".maplibregl-popup summary")
    outside = tab.evaluate("""() => { const card = document.querySelector('.maplibregl-popup-content'), edge = card.getBoundingClientRect();
      return [...card.querySelectorAll('*')].filter((n) => { const r = n.getBoundingClientRect(); return r.width && (r.right > edge.right + 0.5 || r.left < edge.left - 0.5); }).map((n) => n.outerHTML.slice(0, 80))
        .concat([...card.querySelectorAll('div')].filter((n) => n.scrollWidth > n.clientWidth + 1 && n.clientWidth).map((n) => 'scrolls ' + n.className))
        .concat(edge.left < 0 || edge.right > innerWidth ? ['card off screen'] : []); }""")
    assert outside == []
    tab.close()


def test_page_relief_shading_starts_off(page, tmp_path):
    with pytest.raises(ValueError):
        fm.Map(hillshade="yes")
    path = fm.Map(basemap=EMPTY, hillshade="off").save(tmp_path / "h.html")
    tab = page.context.browser.new_page()
    for url in (f"{MAPLIBRE}.js", f"{MAPLIBRE}.css"):
        fulfil(tab, url, library(url))
    tab.route("https://s3.amazonaws.com/**", lambda route: route.abort())
    tab.goto(path.as_uri())
    tab.evaluate("window.fancymap.ready")
    shown = "fancymap.map.getLayoutProperty('fm-hillshade', 'visibility')"
    tab.click("[data-role=button].fm-btn")
    assert tab.evaluate(shown) == "none" and not tab.is_checked("[data-role=hillshade]")
    tab.check("[data-role=hillshade]")
    assert tab.evaluate(shown) == "visible"
    tab.close()
