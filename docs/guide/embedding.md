# Pages with their own panels

A page made by `Map` has one object, `window.fancymap`. Use it after `fancymap.ready`.

```python
import geopandas as gpd
from shapely.geometry import box
import fancymaps as fm

zones = gpd.GeoDataFrame({"code": ["a", "b"], "rent": [900, 1500]},
                         geometry=[box(-71.11, 42.37, -71.10, 42.38), box(-71.10, 42.37, -71.09, 42.38)], crs=4326)
script = """
fancymap.ready.then(() => {
  fancymap.addPanel({ id: 'side', title: 'Zones', content: '<div id="picked"></div>' });
  fancymap.on('select', (e) => { document.getElementById('picked').textContent = e.properties.code; });
  fancymap.on('click', (e) => fancymap.selectFeature(e.layer, { code: e.properties.code }, { popup: false }));
});
"""
m = fm.Map(extra_js=script, extra_css=".fm-window{width:260px}", bounds=(-71.11, 42.37, -71.09, 42.38))
m.add(fm.Polygons(zones, color="rent", name="Zones"))
m.save("app.html")
```

`Map().save("empty.html")` with no layers also gives a page with this object.

| Member | What it does |
|---|---|
| `ready` | promise, resolved when layers and panels are on the map |
| `map` | the MapLibre map |
| `getView()`, `setView(view, animate)` | camera `{center, zoom, pitch, bearing}` or `{bounds}` |
| `layers()`, `features(layer)` | names and GeoJSON features |
| `setVisible(layer, on)`, `isVisible(layer)` | show and hide |
| `setColor(column, layer)`, `getColor(layer)` | colour column |
| `selectFeature(layer, match, {popup, fly})`, `clearSelection()` | `match` is a row number or `{column: value}` |
| `views`, `showView(name)` | [views](views.md) |
| `setThreeD(on)`, `isThreeD()` | 2D and 3D |
| `addPanel({id, title, content, dock, open})`, `removePanel(id)` | own windows, `dock` is `left`, `right` or `bottom` |
| `on(event, fn)` | returns the function that stops listening |

| Event | Data |
|---|---|
| `click` | `{layer, properties, lngLat}` |
| `select` | `{layer, properties}` |
| `view` | camera, after it moves |
| `color` | `{layer, column}` |
| `visibility` | `{layer, visible}` |
| `namedview` | name of the view |

The columns a script reads must be in the layer (`popup` or `columns`).
