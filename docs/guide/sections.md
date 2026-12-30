# Vertical sections

`fancymaps.panels.Section` adds a button. Click two points on the map. The window shows what lies near the line, by distance and depth.

```python
import geopandas as gpd
from shapely.geometry import Point, box
import fancymaps as fm
from fancymaps.panels import Section

blocks = gpd.GeoDataFrame({"height_m": [20.0]}, geometry=[box(-71.107, 42.3718, -71.106, 42.3722)], crs=4326)
wells = gpd.GeoDataFrame({"depth_m": [60.0]}, geometry=[Point(-71.108, 42.372)], crs=4326)
m = fm.Map().add(fm.Buildings(blocks), fm.Points(wells, depth="depth_m"), Section(width_m=100))
m.save("section.html")
```

| Visible layer | In the section |
|---|---|
| points and lines near the line | at their depth |
| surfaces cut by the line | their cut |
| buildings near the line | their height above the ground |
| other polygons cut by the line | a bar at ground level |

The width is the largest distance from the line, chosen in the window. Depths are below the ground, so relief is not drawn. A factor such as `×3 ↕` tells the vertical exaggeration.
