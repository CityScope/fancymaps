# Below the ground

Depths are positive downwards. Formulas are in [Depth](../theory/depth.md).

```python
import geopandas as gpd
from shapely.geometry import LineString, Point
import fancymaps as fm

wells = gpd.GeoDataFrame({"depth_m": [25.0, 120.0]}, geometry=[Point(-71.108, 42.372), Point(-71.104, 42.373)], crs=4326)
tunnel = gpd.GeoDataFrame({"depth_m": [30.0]}, geometry=[LineString([(-71.112, 42.372), (-71.100, 42.374)])], crs=4326)
planes = gpd.GeoDataFrame({"dip": [60.0]}, geometry=[LineString([(-71.106, 42.369), (-71.106, 42.376)])], crs=4326)

m = fm.Map(three_d=True).add(
    fm.Points(wells, depth="depth_m", name="Wells"),
    fm.Lines(tunnel, depth="depth_m", name="Tunnel", width=4),
    fm.Surface3D(planes, dip="dip", bottom=200, name="Planes"))
m.save("below.html")
```

| Layer | Input |
|---|---|
| `Points`, `Lines` | `depth` column, `depth_unit` `"m"` or `"km"` |
| `Surface3D` | polygons with Z as depth |
| `Surface3D` | top edge lines with `dip`, `bottom` and optionally `top` and `dip_direction` |

`Surface3D(bands=5)` splits each surface into depth bands coloured by depth.

A feature without a depth is not drawn, and one warning gives their number. This is a row with an empty `depth`, or a surface with an empty `top`, `bottom`, `dip` or `dip_direction`. A line or surface with a depth at only some vertices raises an error.

## Ground or sea level

Depths are below the local ground surface. `depth_from="sea"` measures them below sea level. Both are the same without `terrain`. The [section](sections.md) draws depths as they are given.

```python
fm.Points(wells, depth="depth_m", name="Wells", depth_from="sea")
```

## Depth at every vertex

A line can change its depth along the way. A surface from the same lines meets it.

```python
road = LineString([(-71.112, 42.372, 10), (-71.106, 42.374, 90), (-71.100, 42.373, 30)])
paths = gpd.GeoDataFrame({"depths": [[10, 90, 30]]}, geometry=[road], crs=4326)

fm.Lines(paths, depth="depths", name="One list per line")
fm.Lines(paths, z_is_depth=True, name="Z of the geometry")
fm.Surface3D(paths, z_is_depth=True, dip=70, bottom=200, name="Under the path")
```

The popup then shows the smallest and the largest depth.

## Points

```python
ores = gpd.GeoDataFrame({"depth_m": [25.0, 120.0], "tonnes": [3.0, 40.0]}, geometry=wells.geometry, crs=4326)
fm.Points(ores, depth="depth_m", size="tonnes", size_range=(3, 14), drop_lines=True, name="Samples")
```

| Argument | Effect |
|---|---|
| `size` | column that sets the radius, shown in the legend |
| `size_range` | smallest and largest radius in pixels |
| `size_scale` | `"sqrt"` (area follows the value) or `"linear"` |
| `drop_lines` | a thin line from the ground to each point |

## Surface edges and uncertain extents

| Argument | Effect |
|---|---|
| `edge_width`, `edge_opacity` | outline. A width of 0 draws none |
| `fade` | boolean column. Surfaces where it is true fade out with depth and have no lower outline |
| `fade_from` | depth where the fading starts, default the top |

```python
sheets = gpd.GeoDataFrame({"assumed": [True]}, geometry=planes.geometry, crs=4326)
fm.Surface3D(sheets, dip=60, bottom=300, fade="assumed", fade_from=100, edge_width=2, name="Assumed")
```

| Control | Effect |
|---|---|
| Ground transparency | how much of what is below shows through |
| Depth exaggeration | factor on depths |

`Map(ground_transparency=0.6)` sets the start value. The legend and the popup show depths, in km from 1000 m on. In 2D a surface shows its outline. These layers are drawn with deck.gl, which the page loads only when it needs it.
