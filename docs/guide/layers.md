# Layers and panels

```python
m = fancymaps.Map(basemap="positron", three_d=False).add(layer, panel).controls(["column"])
m.save("map.html")
```

| Layer | Draws |
|---|---|
| `Polygons` | areas |
| `Hexagons` | H3 cells |
| `Circles` | one circle per row |
| `Buildings` | footprints |
| `Points` | points, at a depth with `depth` |
| `Lines` | lines, at a depth with `depth` |
| `Surface3D` | surfaces [below the ground](below_ground.md) |
| `Raster` | grids and images ([rasters](rasters.md)) |
| `Arrows` | vectors on features ([arrows](rasters.md#arrows)) |

| Panel (`fancymaps.panels`) | Shows |
|---|---|
| `StatsPanel` | statistics of the view |
| `Distribution` | histogram of a column |
| `Correlation` | relation between columns |
| `Ranking` | areas in order |
| `Controls` | colour by, views, 3D and switches |
| `ColumnChart` | chart of the [colour column](colours.md#chart-of-the-active-column) |
| `Section` | [vertical section](sections.md) |
| `Legend` | colour scale, name and colour of every layer; added by itself |

Colour scales: [colours](colours.md). Cards on click: [popups](../popups.md). Area in a notebook: `fancymaps.AreaPicker`.

## Info and hidden layers

Every layer takes these arguments. `Raster` also takes `info` and `visible`.

| Argument | Effect |
|---|---|
| `info` | text behind an "i" button beside the layer in the controls |
| `visible=False` | the layer starts hidden. The controls show it |
| `opacity` | the opacity slider of the controls starts at the value of the first layer |
| `popup_all=True` | folded list of the other columns in the [popup](../popups.md#plain-popup) |

The controls are added by themselves when a layer needs them.

**Size.** Under the background map two sliders: "Text and icon size" (map labels and icons, 50 to 250 %) and "Panel text size" (panels, graphs, popups and lists, 70 to 200 %). The browser keeps both.

**Languages.** The language button offers only the languages that have every text of the map. Translations of the map's own texts: `Map(texts={"es": {"Schools": "Escuelas"}})`; the texts it needs: `m.own_texts()`.

## Lines

```python
import geopandas as gpd
from shapely.geometry import LineString
import fancymaps as fm

routes = gpd.GeoDataFrame({"side": ["left"]}, geometry=[LineString([(-71.11, 42.37), (-71.10, 42.375)])], crs=4326)
m = fm.Map().add(
    fm.Lines(routes, name="Path", width=30, width_unit="m", dash=(3, 2)),
    fm.Lines(routes, name="One way", symbol="arrow"),
    fm.Lines(routes, name="Edge", symbol="triangle", symbol_side="side"))
```

| Argument | Meaning |
|---|---|
| `width`, `width_unit` | `"px"` (screen) or `"m"` (on the ground) |
| `dash` | `(dash, gap)` in multiples of the width |
| `symbol` | `"arrow"`, `"tick"` or `"triangle"`, repeated along the line |
| `symbol_side` | `"left"`, `"right"` or a column with these values, for ticks and triangles |
| `symbol_spacing`, `symbol_size` | pixels |

Left and right follow the drawing direction of the line. A row without a side gets no symbol. Symbols are for lines on the ground.

## One scale for several layers

Pass the same `ColorBy` object to the layers. It is fitted on the values of all of them and the legend shows it once.

```python
scale = fm.ColorBy("rate")
shops = gpd.GeoDataFrame({"rate": [1.0]}, geometry=routes.geometry, crs=4326)
homes = gpd.GeoDataFrame({"rate": [5.0]}, geometry=routes.geometry, crs=4326)
fm.Map().add(fm.Lines(shops, name="Shops", color=scale), fm.Lines(homes, name="Homes", color=scale))
```
