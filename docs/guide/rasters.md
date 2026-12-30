# Rasters and arrows

## Raster

`fancymaps.Raster` puts a picture of a grid on the map. The picture is inside the page. Arrays need their bounds and have the north row first. GeoTIFF files need `fancymaps[raster]`.

```python
import numpy as np
import fancymaps as fm

values = np.sin(np.linspace(0, 6, 200))[None, :] + np.cos(np.linspace(0, 4, 150))[:, None]
m = fm.Map().add(fm.Raster(values, bounds=(-71.12, 42.36, -71.09, 42.39), name="Index", cmap="viridis", opacity=0.6))
m.save("raster.html")
```

| Input | Arguments | Legend |
|---|---|---|
| one band | `cmap`, `domain`, `unit` | ramp and histogram |
| classes | `classes={value: colour}`, `labels` | classes and their share |
| three bands | `rgb=(3, 2, 1)`, `domain` | name |

`nodata` values are transparent. `max_pixels` bounds the size of the page. `opacity_slider=True` adds a slider of this raster to the controls. When the raster is the first layer, the general opacity slider of the controls sets it. A raster of one constant value is drawn in the first colour of the map. `info` and `visible` work as in [layers](layers.md#info-and-hidden-layers).

## Arrows

`fancymaps.Arrows` draws vectors on features. Sets differ by grey level, width and dash, never by colour.

```python
import geopandas as gpd
from shapely.geometry import box

roofs = gpd.GeoDataFrame({"azimuth": [180.0, 90.0]}, geometry=[box(-71.11, 42.37, -71.1098, 42.3702), box(-71.109, 42.37, -71.1088, 42.3702)], crs=4326)
m = fm.Map().add(fm.Polygons(roofs, name="Roofs"), fm.Arrows(roofs, bearing="azimuth", length_m=20, name="Azimuth"))
```

| Argument | Meaning |
|---|---|
| `bearing`, `length`, `length_m`, `scale` | one arrow from the centre |
| `segments` | column of arrows made with `fancymaps.pack_segments` |
| `style` | `"arrow"` or `"dimension"` |
| `bidirectional`, `width`, `dash`, `gray` | look |
| `head_max_m` | largest head in metres, default 6. The head is 30 % of the arrow up to this |

`pack_segments` takes metres in a projected system and the centre of the bounding box of the feature. Join several lists to give one feature several arrows.
