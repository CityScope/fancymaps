# fancymaps

Interactive maps of any spatial data in one HTML page.

```bash
pip install "fancymaps[notebook] @ git+https://github.com/CityScope/fancymaps.git"
```

```python
from fancymaps import AreaPicker, Hexagons, Map

picker = AreaPicker()          # default: Cambridge, MA
picker.widget()                # draw, upload or search
area = picker.area

m = Map().add(Hexagons(cells, color="population")).controls(["population"])
m.save("map.html")
```

| Feature | Guide |
|---|---|
| views, colour scales, chart | [views](docs/guide/views.md), [colours](docs/guide/colours.md) |
| rasters, arrows | [rasters](docs/guide/rasters.md) |
| 3D, below the ground, sections | [3D](docs/guide/3d.md), [below](docs/guide/below_ground.md), [sections](docs/guide/sections.md) |
| own panels, widgets | [embedding](docs/guide/embedding.md), [widgets](docs/guide/widgets.md) |

Embed in mkdocs:

```html
<iframe src="map.html" style="width:100%;height:500px;border:0"></iframe>
```

- Example: [Cambridge: map layers](examples/cambridge_layers/cambridge_layers.ipynb) [![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/CityScope/fancymaps/blob/main/examples/cambridge_layers/cambridge_layers.ipynb)
- Design: [docs/DESIGN.md](docs/DESIGN.md)

Licence: [EUPL-1.2](LICENSE)
