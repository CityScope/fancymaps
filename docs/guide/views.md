# Views

A view is a named set of layers and settings. The controls show a "View" dropdown. The map starts on the first view.

```python
import geopandas as gpd
from shapely.geometry import box
import fancymaps as fm

blocks = gpd.GeoDataFrame(
    {"height_m": [8.0, 22.0, 41.0], "use": ["home", "shop", "home"]},
    geometry=[box(-71.11 + i * 0.002, 42.37, -71.109 + i * 0.002, 42.371) for i in range(3)], crs=4326)

m = fm.Map().add(fm.Buildings(blocks, name="Buildings"))
m.add(fm.View("Height", color=fm.ColorBy("height_m", limits=30, unit="m"), three_d=True, info="Height against 30 m."),
      fm.View("Use", color="use", popup=["use"], three_d=False))
m.save("views.html")
```

| Argument | What it sets | Default |
|---|---|---|
| `layers` | names of the layers shown | all but the [hidden](layers.md#info-and-hidden-layers) ones |
| `color` | a column of the first layer, or `{layer: column}` | unchanged |
| `arrows` | names of the `Arrows` layers shown | as `layers` |
| `rasters` | names of the `Raster` layers shown | as `layers` |
| `popup` | columns of the first layer, or `{layer: columns}` | the layer's own |
| `three_d` | 3D or 2D | unchanged |
| `basemap` | basemap key | unchanged |
| `info` | text behind the "i" button | none |
| `choices` | `{title: option}`, one selector per title | one "View" dropdown |

`Map.controls` is added by itself when there are views.

## Several choices

With many views, split them in independent choices. Up to three options are buttons, more are a dropdown. The "i" button is beside the first title.

```python
m = fm.Map().add(fm.Buildings(blocks, name="Buildings"))
for show, column in {"Height": "height_m", "Use": "use"}.items():
    for look, tilted in {"Flat": False, "3D": True}.items():
        m.add(fm.View(f"{show}, {look}", color=column, three_d=tilted, choices={"Show": show, "Look": look}))
m.controls(sections=["view", "background"], open=True)
```

`Map.controls` takes the `sections` of the panel to show (`view`, `background`, `shape`, `overlays`, `color`, `rasters`, `ground`) and `open`, which starts it open. On a phone it starts closed.

## One colour

A hex colour in place of a column draws that layer in one colour, for example as a grey background. Other views give it its colours back. It does not apply to rasters.

```python
m.add(fm.View("Outlines", color="#888888"))
```
