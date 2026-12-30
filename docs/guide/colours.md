# Colours

`fancymaps.ColorBy` is the scale of one column. The layers, the legend, the popup, the controls and the chart share it. Formulas are in [Colour](../theory/colour.md).

| Column | Scale |
|---|---|
| numbers | ramp between the 2nd and 98th percentile |
| numbers with `limits` | good to bad, turning at each limit |
| text | one colour per category |
| `True` and `False` | two colours, shown as yes and no |
| missing values | grey, shown as "No data" |

```python
import fancymaps as fm

fm.ColorBy("rent", domain=(500, 3000), unit="$", digits=0)
fm.ColorBy("noise", limits=[55, 65], unit="dB")               # higher is worse
fm.ColorBy("trees", limits=20, worse="low")                    # lower is worse
fm.ColorBy("use", order=["home", "shop"], labels={"home": "Housing"})
```

| Argument | Meaning |
|---|---|
| `limits` | one number or increasing numbers |
| `worse` | `"high"` or `"low"`, with `limits` |
| `unit`, `digits` | how values are written |
| `categories` | values, or `{value: colour}` |
| `order`, `labels` | order and text of the categories |
| `missing` | colour of the missing values, grey by default |

## Colour-blind safe colours

`fancymaps.SAFE_COLORS` holds eight colours (Okabe and Ito) that stay apart with the common forms of colour blindness. Use them for a few categories.

```python
kinds = ["home", "shop", "school"]
fm.ColorBy("use", categories=dict(zip(kinds, fm.SAFE_COLORS)))
```

## Colour by for any layer

```python
import geopandas as gpd
from shapely.geometry import Point, box

zones = gpd.GeoDataFrame({"rent": [900, 1500]}, geometry=[box(-71.11, 42.37, -71.10, 42.38), box(-71.10, 42.37, -71.09, 42.38)], crs=4326)
trees = gpd.GeoDataFrame({"age": [3, 40]}, geometry=[Point(-71.105, 42.375), Point(-71.095, 42.375)], crs=4326)

m = fm.Map().add(fm.Polygons(zones, name="Zones"), fm.Points(trees, name="Trees"))
m.controls({"Zones": ["rent"], "Trees": ["age"]})
```

## Chart of the active column

`fancymaps.panels.ColumnChart` draws the column that colours the map.

| Column | Chart |
|---|---|
| numbers | histogram, or cumulative share with the limits marked |
| categories | one bar per category |

```python
from fancymaps.panels import ColumnChart

m.add(ColumnChart(bins=20))
```

`weight="population"` sums a column instead of counting features.
