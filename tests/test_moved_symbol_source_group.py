"""A group with ``symbol_source_group`` draws its circle layers as icons on the other group's source."""
import json
import re

import geopandas as gpd
import pytest
from shapely.geometry import Polygon

from geohierarchy import GeoHierarchy
from fancymaps.map.hierarchy import HierarchyMap


def test_default_symbol_source_group_is_none(tmp_path):
    gdf = gpd.GeoDataFrame({"id": [1], "v": [1.0]}, geometry=[Polygon([(0, 0), (1, 0), (1, 1)])], crs=4326)
    gh = GeoHierarchy(crs=4326)
    gh.add_level("a", gdf, id_col="id")
    assert HierarchyMap(gh, levels=["a"], tiles_dir=str(tmp_path)).symbol_source_group is None


def test_circle_shim_template_is_valid_json_slot():
    from fancymaps.templates import _js_template
    js = _js_template("circle_symbols_js.js", [json.dumps({"circles:a_circle": {"circle-radius": 5}})])
    assert "__PY_0__" not in js and re.search(r"var PAINT = \{", js)
