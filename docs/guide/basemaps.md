# Background maps

The default is OpenFreeMap. The controls offer its four styles: `positron`, `bright`, `liberty`, `dark`.

| Other background | How |
|---|---|
| satellite imagery (Esri) | `"satellite"` |
| black and white | `"bw"` |
| raster tiles of any provider | `fancymaps.TileBasemap` |
| a MapLibre style | its URL as `basemap` |

`basemap` picks the one at start. `basemaps` adds more to the dropdown.

```python
import fancymaps as fm

own = fm.TileBasemap("City tiles", "https://tiles.example.org/{z}/{x}/{y}.png",
                     "&copy; The provider of the tiles", gray=True)
m = fm.Map(basemap="satellite", basemaps=["bw", own]).controls()
```

`TileBasemap` needs the attribution of the provider, which the map shows. Check the terms of use of the provider. Dark mode switches to the `dark` style.
