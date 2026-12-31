"""Scales, views, arrows, rasters, depth, packing and widgets of the Map, without a browser."""
from __future__ import annotations

import base64
import gzip
import io
import json

import geopandas as gpd
import numpy as np
import pytest
from shapely.geometry import LineString, Point, Polygon, box

import fancymaps as fm
from fancymaps import widgets
from fancymaps.map import encode
from fancymaps.panels import ColumnChart, Section


def config(page: str) -> dict:
    return json.loads(page.split("window.__fancymap=", 1)[1].split(";</script>", 1)[0])


def squares(n: int = 4):
    return gpd.GeoDataFrame({"height_m": [5.0, 20.0, 35.0, None][:n], "used": [True, False, True, None][:n],
                             "use": ["home", "shop", "home", None][:n], "angle": [0.0, 90.0, 180.0, None][:n]},
                            geometry=[box(-71.11 + i * 0.001, 42.37, -71.1095 + i * 0.001, 42.3705) for i in range(n)], crs=4326)


def test_threshold_scale_is_yellow_at_the_limit_and_reversible():
    scale = fm.ColorBy("v", limits=10, domain=(0, 30), unit="m").fit([0, 10, 30, None])
    assert scale.colors([0, 10, 30, None]) == ["#0072b2", "#f0e442", "#d55e00", "#999999"]
    item = scale.legend_item()
    assert item["limits"] == [10.0] and item["missing"] == "#999999" and item["unit"] == "m"
    low = fm.ColorBy("v", limits=10, worse="low", domain=(0, 30)).fit([0, 30])
    assert low.colors([0, 30]) == ["#d55e00", "#0072b2"]
    two = fm.ColorBy("v", limits=[10, 20], domain=(0, 30)).fit([0, 30])
    assert [v for v, _ in two.spec()["stops"]] == [0, 10, 20, 30]
    with pytest.raises(ValueError):
        fm.ColorBy("v", limits=[2, 1])


def test_colour_of_missing_values():
    scale = fm.ColorBy("height_m", missing="#eeeeee").fit(squares()["height_m"])
    assert scale.colors(squares()["height_m"])[-1] == scale.spec()["missing"] == scale.legend_item()["missing"] == "#eeeeee"


def test_booleans_labels_and_order():
    scale = fm.ColorBy("b").fit([True, False, None])
    assert scale.colors([True, False, None]) == ["#d55e00", "#0072b2", "#999999"]
    assert scale.spec()["labels"] == {"false": "common.no", "true": "common.yes"}
    cats = fm.ColorBy("c", order=["z", "a"], labels={"a": "A"}).fit(["a", "z", "m"])
    assert list(cats.spec()["categories"]) == ["z", "a", "m"] and cats.spec()["labels"] == {"a": "A"}
    assert fm.ColorBy("n", categories=[1, 2]).fit([1.0, 2.0]).colors([2.0]) == ["#e07b1a"]


def test_colour_by_of_any_layer_and_views():
    points = gpd.GeoDataFrame({"n": [1.0, 2.0]}, geometry=[Point(-71.11, 42.37), Point(-71.1, 42.37)], crs=4326)
    m = fm.Map().add(fm.Buildings(squares(), name="B"), fm.Points(points, name="P"))
    m.controls({"B": ["height_m"], "P": ["n"]})
    m.add(fm.View("one", layers=["B"], color="use", popup=["height_m"], info="About"), fm.View("two", three_d=True))
    cfg = config(m.to_html())
    controls = next(p for p in cfg["panels"] if p["name"] == "controls")
    assert [c["key"] for c in controls["colorColumns"]] == ["height_m", "use"]
    assert controls["colorGroups"][0]["key"] == "P" and controls["colorGroups"][0]["columns"] == ["n"]
    assert controls["views"][0]["visible"] == ["B"] and controls["views"][1]["visible"] == ["B", "P"]
    assert controls["views"][0]["color"] == {"B": "use"} and controls["views"][1]["threeD"] is True
    assert "n" in cfg["layers"][1]["scales"]
    assert "About" in m.own_texts()
    with pytest.raises(ValueError):
        fm.Map().add(fm.Polygons(squares()), fm.View("x", layers=["no"])).to_html()
    with pytest.raises(ValueError):
        fm.Map().add(fm.Polygons(squares())).controls(["no"])


def test_views_with_choices_and_sections():
    m = fm.Map().add(fm.Polygons(squares(), name="A"))
    for show in ("height_m", "angle"):
        for look in (False, True):
            m.add(fm.View(f"{show} {look}", color=show, three_d=look, choices={"Show": show, "Look": str(look)}))
    m.controls(sections=["view", "background"], open=True)
    options = next(p for p in config(m.to_html())["panels"] if p["name"] == "controls")
    options = options.get("options", options)
    assert options["views"][1]["choices"] == [{"title": "Show", "label": "height_m"}, {"title": "Look", "label": "True"}]
    assert options["sections"] == ["view", "background"] and options["open"]
    assert {"Show", "Look"} <= set(m.own_texts())
    with pytest.raises(ValueError, match="sections"):
        m.controls(sections=["nothing"])
    with pytest.raises(ValueError, match="same choices"):
        m.add(fm.View("again", choices={"Show": "angle", "Look": "True"})).to_html()
    with pytest.raises(ValueError, match="same titles"):
        fm.Map().add(fm.Polygons(squares()), fm.View("x", choices={"Show": "a"}), fm.View("y")).to_html()


def test_arrows_from_segments_and_bearings():
    base = squares(2)
    one = fm.pack_segments(0, 0, 10, 0, 0, 0)
    assert one == [0, 0, 100, 0]
    arrows = fm.Arrows(base.assign(seg=[one + one, None]), segments="seg", name="A")
    assert len(arrows.table) == 1 and arrows.legend_items()[0]["length"] == [10.0, 10.0]
    bearing = fm.Arrows(base, bearing="angle", length_m=20, style="dimension", gray=0.5)
    assert bearing.legend_items()[0]["length"] == [20.0, 20.0]
    assert bearing.paint()["line-color"] == "#808080"
    with pytest.raises(ValueError):
        fm.Arrows(base)


def test_raster_array_is_resampled_to_mercator():
    values = np.repeat(np.arange(100.0)[:, None], 10, axis=1)
    raster = fm.Raster(values, bounds=(0, 0, 10, 70), name="R", domain=(0, 99))
    rows = raster.image.shape[0]
    spec = raster.spec()
    assert spec["url"].startswith("data:image/png;base64,") and spec["coordinates"][0] == [0, 70]
    # the middle row of a mercator picture lies north of the middle latitude
    from PIL import Image

    picture = np.array(Image.open(io.BytesIO(base64.b64decode(spec["url"].split(",")[1]))))
    assert picture.shape[0] == rows
    middle_lat = np.degrees(2 * np.arctan(np.exp(np.log(np.tan(np.pi / 4 + np.radians(70) / 2)) / 2)) - np.pi / 2)
    assert middle_lat > 35
    assert sum(raster.legend_items()[0]["hist"]) == raster.image.shape[0] * raster.image.shape[1]
    classes = fm.Raster(np.array([[1, 2], [2, np.nan]]), bounds=(0, 0, 1, 1), classes={1: "#000000", 2: "#ffffff"})
    assert classes.spec()["paint"]["raster-resampling"] == "nearest" and "raster-resampling" not in raster.spec()["paint"]
    assert classes.legend_items()[0]["shares"][1] > classes.legend_items()[0]["shares"][0]
    assert classes.image[..., 3].min() == 0
    with pytest.raises(ValueError):
        fm.Raster(values)


def test_geotiff(tmp_path):
    rasterio = pytest.importorskip("rasterio")
    from rasterio.transform import from_bounds

    path = tmp_path / "a.tif"
    with rasterio.open(path, "w", driver="GTiff", height=4, width=4, count=1, dtype="float32", crs="EPSG:4326",
                       transform=from_bounds(-71.11, 42.37, -71.10, 42.38, 4, 4)) as out:
        out.write(np.ones((1, 4, 4), "float32"))
    raster = fm.Raster(path)
    assert raster.bounds == pytest.approx([-71.11, 42.37, -71.10, 42.38], abs=1e-4)


def test_depth_of_points_and_surfaces():
    points = gpd.GeoDataFrame({"d": [0.1, 0.3]}, geometry=[Point(-71.11, 42.37), Point(-71.1, 42.37)], crs=4326)
    layer = fm.Points(points, depth="d", depth_unit="km", name="H")
    spec = layer.spec()
    assert spec["type"] == "deep" and spec["data"]["features"][1]["geometry"]["coordinates"][2] == 300
    assert layer.legend_items()[0]["range"] == [100.0, 300.0]
    line = gpd.GeoDataFrame({"dip": [45.0]}, geometry=[LineString([(-71.11, 42.37), (-71.10, 42.37)])], crs=4326)
    surface = fm.Surface3D(line, dip="dip", bottom=100, name="S")
    assert surface.table.depth_bottom_m.iloc[0] == 100
    ring = np.array(surface.table.geometry.iloc[0].exterior.coords)
    # 45 degrees: 100 m down, 100 m to the right of the eastward line (south)
    assert (ring[:, 1].max() - ring[:, 1].min()) * 111132 == pytest.approx(100, rel=0.01)
    assert ring[np.argmax(ring[:, 2]), 1] < 42.37
    banded = fm.Surface3D(line, dip=90, bottom=100, bands=4, name="B")
    assert len(banded.table) == 4 and banded.table.depth_m.tolist() == [12.5, 37.5, 62.5, 87.5]
    flat = gpd.GeoDataFrame(geometry=[Polygon([(0, 0, 1), (1, 0, 1), (1, 1, 2)])], crs=4326)
    assert fm.Surface3D(flat, depth_unit="km").table.depth_bottom_m.iloc[0] == 2000
    with pytest.raises(ValueError):
        fm.Surface3D(line)


def test_page_with_depth_has_controls_and_deck():
    points = gpd.GeoDataFrame({"d": [5.0]}, geometry=[Point(-71.1, 42.37)], crs=4326)
    page = fm.Map().add(fm.Points(points, depth="d")).to_html()
    assert "deck.gl@" in page and config(page)["ground"] == 0.6
    assert [p["name"] for p in config(page)["panels"]] == ["legend", "controls"]
    assert "deck.gl@" not in fm.Map().add(fm.Points(points)).to_html()


def test_extra_code_bounds_and_terrain(tmp_path):
    m = fm.Map(bounds=(-71.2, 42.3, -71.0, 42.4), terrain=True, exaggeration=2, extra_js="window.mine=1;", extra_css=".a{}")
    page = m.save(tmp_path / "e.html").read_text()
    cfg = config(page)
    assert cfg["bounds"] == [[-71.2, 42.3], [-71.0, 42.4]] and cfg["terrain"]["exaggeration"] == 2
    assert page.index("window.mine=1") > page.index("window.__fancymap=") and ".a{}" in page
    assert cfg["panels"][0]["threeD"]["terrain"].endswith("{z}/{x}/{y}.png")


def test_large_layers_are_packed_and_read_back():
    n = encode.PACK_ROWS
    collection = {"type": "FeatureCollection", "features": [
        {"type": "Feature", "properties": {"a": i}, "geometry": {"type": "Polygon", "coordinates": [[[i * 1e-6, 1], [2, 3], [4, 5], [i * 1e-6, 1]]]}}
        for i in range(n)]}
    body = json.loads(gzip.decompress(base64.b64decode(encode.pack(collection)["packed"])))
    assert body["cols"]["a"][:3] == [0, 1, 2] and body["shapes"][0] == ["Polygon", [4]]
    xy = np.cumsum(np.array(body["xy"]).reshape(-1, 2), axis=0)
    assert xy[4].tolist() == [1, 1_000_000]
    collection["features"] = collection["features"][:3]
    assert encode.pack(collection) is collection


def test_panels_of_chart_and_section():
    assert Section(width_m=75).widths.count(75) == 1
    assert ColumnChart(bins=5).payload()["bins"] == 5
    with pytest.raises(ValueError):
        Section(widths=[-1])
    with pytest.raises(ValueError):
        ColumnChart(bins=1)


def test_file_picker_and_matcher(tmp_path, monkeypatch):
    path = tmp_path / "a.geojson"
    path.write_text("{}")
    monkeypatch.setenv(widgets.AUTO_ACCEPT, "1")
    assert fm.pick_file(preset=path).path == path
    with pytest.raises(ValueError):
        fm.FilePicker(types=[".gpkg"], preset=path)
    assert fm.FilePicker().upload("b.txt", b"x").read_bytes() == b"x"
    clusters = squares(2).assign(cluster=[0, 1])
    matcher = fm.match_classes(clusters, ["roof", "tree"], preset={0: "roof", 1: "tree"})
    assert matcher.mapping == {0: "roof", 1: "tree"}
    with pytest.raises(ValueError):
        fm.match_classes(clusters, ["roof", "tree"], preset={0: "roof"})
    assert fm.ClassMatcher(np.array([[1, 2], [2, 1]]), ["x", "y"], bounds=(0, 0, 1, 1)).ids == [1, 2]
    picker = fm.AreaPicker.choose(bbox=(0, 0, 1, 1))
    picker.delete()
    picker.reset()
    assert picker.area.total_bounds.tolist() == [0, 0, 1, 1]
    with pytest.raises(ValueError):
        fm.AreaPicker.choose(bbox=(0, 0, 1, 1), place="x")


def test_widget_boxes():
    pytest.importorskip("anywidget")
    fm.FilePicker().widget()
    matcher = fm.ClassMatcher(squares(2).assign(cluster=[0, 1]), ["a", "b"])
    box_ = matcher.widget()
    box_.children[1].children[1].value = "a"
    assert matcher.choice == {0: "a"}
