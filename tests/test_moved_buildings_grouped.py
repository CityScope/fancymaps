"""The grouped rectangles of the building tiles (one per H3 cell of the grouping resolution)."""
import geopandas as gpd
from shapely.geometry import box

from fancymaps.tiles.buildings import building_table, grouped_table


def test_buildings_in_one_cell_become_one_rectangle():
    b = gpd.GeoDataFrame({"height_m": [6, 18]}, geometry=[box(-71.06, 42.36, -71.0599, 42.3601), box(-71.0598, 42.3601, -71.0597, 42.3602)], crs=4326)
    t = building_table(b)
    g = grouped_table(t, group_res=7)   # a coarse cell: both buildings in one group
    assert len(g) == 1 and int(g["n"].iloc[0]) == 2
    minx, miny, maxx, maxy = g.geometry.iloc[0].bounds
    assert minx <= -71.0599 and maxx >= -71.0597 and maxy >= 42.3602
    assert 6 <= int(g["height_m"].iloc[0]) <= 18
    assert g["h3_11"].iloc[0] in set(t["h3_11"])


def test_far_buildings_stay_apart():
    b = gpd.GeoDataFrame({"height_m": [6, 6]}, geometry=[box(-71.06, 42.36, -71.0599, 42.3601), box(-71.00, 42.40, -70.9999, 42.4001)], crs=4326)
    assert len(grouped_table(building_table(b), group_res=9)) == 2
