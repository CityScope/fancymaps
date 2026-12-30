"""Merged archives of unit tiles."""
import gzip

import mapbox_vector_tile as mvt
import numpy as np
from pmtiles.reader import MmapSource, Reader
from pmtiles.tile import Compression, TileType
from pmtiles.writer import Writer

from fancymaps.tiles.levels import significant
from fancymaps.tiles.merge import merge_level, merge_tiles


def _tile(cell: str, los: float, extra: int, x: int = 10) -> bytes:
    return mvt.encode([{"name": "h3_7", "features": [{"geometry": f"POINT({x} 10)", "properties": {"_h3_7_h3_cell": cell, "level_of_service": los, "households": extra}}]}])


def _archive(path, tiles: dict) -> None:
    with open(path, "wb") as f:
        w = Writer(f)
        for tile_id, data in sorted(tiles.items()):
            w.write_tile(tile_id, gzip.compress(data))
        w.finalize({"tile_type": TileType.MVT, "tile_compression": Compression.GZIP, "min_zoom": 0, "max_zoom": 1, "min_lon_e7": 0, "min_lat_e7": 0, "max_lon_e7": 10, "max_lat_e7": 10},
                   {"vector_layers": [{"id": "h3_7", "fields": {"_h3_7_h3_cell": "String", "level_of_service": "Number", "households": "Number"}}]})


def test_merge_tiles_keeps_features_and_painted_properties():
    merged = mvt.decode(merge_tiles([_tile("a", 1.5, 3), _tile("b", 1.5, 4, 20)], ["level_of_service"]))["h3_7"]["features"]
    assert [f["properties"] for f in merged] == [{"_h3_7_h3_cell": "a", "level_of_service": 1.5}, {"_h3_7_h3_cell": "b", "level_of_service": 1.5}]
    assert [f["geometry"]["coordinates"][0] for f in merged] == [10, 20]


def test_merge_level_replaces_chunks(tmp_path):
    (tmp_path / "h3_7").mkdir()
    _archive(tmp_path / "h3_7" / "chunk_01.pmtiles", {0: _tile("a", 1.0, 1), 1: _tile("a", 1.0, 1)})
    _archive(tmp_path / "h3_7" / "chunk_02.pmtiles", {1: _tile("b", 2.0, 2)})
    out = merge_level(tmp_path, "h3_7", ["level_of_service"], workers=1)
    assert out == tmp_path / "h3_7.pmtiles" and not (tmp_path / "h3_7").exists()
    with open(out, "rb") as f:
        reader = Reader(MmapSource(f))
        tile = mvt.decode(gzip.decompress(reader.get(1, 0, 0)))
        assert set(reader.metadata()["vector_layers"][0]["fields"]) == {"_h3_7_h3_cell", "level_of_service"}
    assert len(tile["h3_7"]["features"]) == 2


def test_merge_tiles_shortens_fractions_only():
    f = mvt.decode(merge_tiles([_tile("a", 12.3456, 12345), _tile("b", 0.0012345, 7, 20)], figures=3))["h3_7"]["features"]
    assert [round(x["properties"]["level_of_service"], 7) for x in f] == [12.3000002, 0.00123]
    assert [x["properties"]["households"] for x in f] == [12345, 7]


def test_significant():
    out = significant(np.array([0.0, 1234.5, -0.0012345, np.nan, 99.96]))
    np.testing.assert_allclose(out, [0, 1230, -0.00123, np.nan, 100], rtol=1e-5)
