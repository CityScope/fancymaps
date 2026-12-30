"""The simple Map interface, AreaPicker without network and the zip download."""
from __future__ import annotations

import json
import zipfile

import geopandas as gpd
import pandas as pd
import pytest
from shapely.geometry import LineString, Point, box

import fancymaps as fm
from fancymaps import aoi


def squares():
    return gpd.GeoDataFrame({"pop": [1.0, 50.0, None], "kind": ["a", "b", "a"], "height_m": [3.0, None, 9.0]},
                            geometry=[box(-71.11 + i * 0.01, 42.37, -71.10 + i * 0.01, 42.38) for i in range(3)], crs=4326)


def config(page: str) -> dict:
    text = page.split("window.__fancymap=", 1)[1].split(";</script>", 1)[0]
    return json.loads(text)


def test_map_with_every_layer(tmp_path):
    points = gpd.GeoDataFrame({"n": [1]}, geometry=[Point(-71.1, 42.37)], crs=4326)
    lines = gpd.GeoDataFrame({"n": [1]}, geometry=[LineString([(-71.1, 42.37), (-71.09, 42.38)])], crs=4326)
    cells = pd.DataFrame({"h3_cell": ["892a30660c3ffff"], "pop": [3]})
    m = fm.Map().add(fm.Polygons(squares(), color="pop"), fm.Hexagons(cells), fm.Circles(squares(), size="pop", name="c"),
                     fm.Buildings(squares()), fm.Points(points), fm.Lines(lines)).controls(["pop"])
    path = m.save(tmp_path / "a" / "map.html")
    cfg = config(path.read_text())
    assert [layer["type"] for layer in cfg["layers"]] == ["fill", "fill", "circle", "fill", "circle", "line"]
    assert [p["name"] for p in cfg["panels"]] == ["legend", "controls"]
    radius = [f["properties"]["_radius"] for f in cfg["layers"][2]["data"]["features"]]
    assert radius[1] == 20 and radius[2] == 2
    assert [f["properties"]["_height"] for f in cfg["layers"][3]["data"]["features"]] == [3.0, 6.0, 9.0]
    assert cfg["bounds"][0][0] < -71.10


def test_legend_without_controls_and_default_centre():
    cfg = config(fm.Map().add(fm.Polygons(squares(), color="kind")).to_html())
    assert cfg["panels"][0]["items"][0]["categories"].keys() == {"a", "b"}
    assert config(fm.Map().to_html())["center"] == [-71.11, 42.375]


def test_legend_names_every_layer():
    points = gpd.GeoDataFrame({"n": [1.0]}, geometry=[Point(-71.1, 42.37)], crs=4326)
    layers = [fm.Polygons(squares(), color="pop", name="Zones"), fm.Points(points, color="#c0392b", name="Schools"),
              fm.Polygons(squares(), color="pop", name="Copy"), fm.Circles(points, size="n", name="Stops")]
    items = config(fm.Map().add(*layers).to_html())["panels"][0]["items"]
    assert [(i["type"], i["title"]) for i in items] == [("ramp", "Pop"), ("layer", "Schools"), ("circles", "Stops: n")]
    assert "fm:Copy" in items[0]["layers"]
    legend = config(fm.Map().add(*layers).controls(["pop"]).to_html())["panels"][0]
    assert legend["follow"] and [i["title"] for i in legend["items"]] == ["Schools", "Pop", "Stops: n"]   # "Copy" keeps its own scale


def test_only_complete_languages_are_offered():
    def langs(m):
        page = m.to_html()
        return list(json.loads(page.split("window.FM_TEXTS=")[1].split(";</script>")[0])["langs"])

    layer = fm.Polygons(squares(), color="#3a9d5d", name="Parks", popup=["pop"])
    assert langs(fm.Map().add(layer)) == ["en"]
    assert langs(fm.Map(texts={"es": {"Parks": "Parques", "pop": "población"}, "fr": {"Parks": "Parcs"}}).add(layer).controls()) == ["en", "es"]
    assert len(langs(fm.Map())) > 10


def test_a_page_without_panels_has_the_events_it_uses():
    page = fm.Map().to_html()
    assert page.index("F.on = F.on ||") < page.index("F.on('basemap'")


def test_hierarchy_level_and_errors():
    from geohierarchy.aggregation import Sum
    from geohierarchy.core import GeoHierarchy

    gh = GeoHierarchy(crs="EPSG:4326")
    gh.add_level("d", squares().assign(gid=list("xyz"))[["gid", "pop", "geometry"]], id_col="gid", agg=Sum())
    assert len(fm.Polygons(gh, level="d").table) == 3
    with pytest.raises(ValueError):
        fm.Polygons(gh)
    with pytest.raises(ValueError):
        fm.Polygons(squares(), color="missing")
    with pytest.raises(TypeError):
        fm.Map().add(3)


def test_color_scale():
    scale = fm.ColorBy("v", domain=(0, 10)).fit([0, 10])
    assert scale.colors([0, 10, None]) == ["#a50026", "#006837", "#999999"]


def test_area_sources(tmp_path, monkeypatch):
    def fake(query, cache_dir=None):
        return gpd.GeoDataFrame({"name": [query]}, geometry=[box(0, 0, 1, 1)], crs=4326)

    monkeypatch.setattr("geohierarchy.geocoding.get_city_geometry", fake)
    assert aoi.AreaPicker().area.total_bounds.tolist() == [0, 0, 1, 1]
    picker = aoi.AreaPicker.from_place("x")
    picker.delete()
    with pytest.raises(ValueError):
        _ = picker.area
    squares().to_file(tmp_path / "a.geojson", driver="GeoJSON")
    squares().to_file(tmp_path / "a.gpkg")
    squares().to_file(tmp_path / "s.shp")
    with zipfile.ZipFile(tmp_path / "s.zip", "w") as z:
        for part in tmp_path.glob("s.*"):
            if part.suffix != ".zip":
                z.write(part, part.name)
    for name in ("a.geojson", "a.gpkg", "s.zip"):
        assert len(aoi.AreaPicker.from_file(tmp_path / name).area) == 1
    picker.upload("up.geojson", (tmp_path / "a.geojson").read_bytes())
    assert picker.area.total_bounds[0] == pytest.approx(-71.11)
    assert aoi.AreaPicker.from_bounds(0, 0, 1, 2).area.total_bounds.tolist() == [0, 0, 1, 2]
    with pytest.raises(ValueError):
        aoi.AreaPicker.from_bounds(1, 0, 0, 1)


def test_default_area_offline(monkeypatch):
    def down(*a, **k):
        raise OSError("offline")

    monkeypatch.setattr("geohierarchy.geocoding.get_city_geometry", down)
    assert aoi.AreaPicker().area.total_bounds.tolist() == list(aoi.DEFAULT_BOUNDS)


def test_widget_edit_and_delete(monkeypatch):
    pytest.importorskip("anywidget")
    picker = aoi.AreaPicker.from_bounds(0, 0, 1, 1)
    picker.widget()
    assert len(picker._map.features) == 1
    picker._map.features = []
    with pytest.raises(ValueError):
        _ = picker.area
    picker._map.features = [{"type": "Feature", "properties": {},
                             "geometry": {"type": "Polygon", "coordinates": [[[0, 0], [2, 0], [2, 2], [0, 0]]]}}]
    assert picker.area.total_bounds.tolist() == [0, 0, 2, 2]


def test_download(tmp_path):
    folder = tmp_path / "run"
    folder.mkdir()
    (folder / "x.txt").write_text("x")
    path = fm.download(folder, str(tmp_path / "out"))
    assert zipfile.ZipFile(path).namelist() == ["run/x.txt"]
    with pytest.raises(FileNotFoundError):
        fm.download(tmp_path / "no", "n")
