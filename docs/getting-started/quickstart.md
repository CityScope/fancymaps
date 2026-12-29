# Quickstart

H3 cells coloured by a column, saved as `map.html`.

```python
import geopandas as gpd
from shapely.geometry import box
from geohierarchy import h3_cells
from fancymaps import Hexagons, Map

cells = h3_cells(gpd.GeoSeries([box(-71.12, 42.36, -71.09, 42.38)], crs=4326), resolution=9)
cells["people"] = range(len(cells))

Map().add(Hexagons(cells, color="people")).controls(["people"]).save("map.html")
```

Next: [layers and panels](../guide/layers.md).
