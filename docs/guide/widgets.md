# Notebook widgets

Needs `fancymaps[notebook]`. Each widget also runs unattended with `auto_accept=True` or the environment variable `FANCYMAPS_AUTO_ACCEPT=1`.

## Area

```python
import fancymaps as fm

picker = fm.AreaPicker.choose(bbox=(-71.12, 42.36, -71.09, 42.39), auto_accept=True)
area = picker.area
```

`choose` takes one of `file`, `place` or `bbox`. The widget draws, edits, deletes, searches, uploads and resets. "Undo" and `picker.undo()` go back one change.

## File

```python
picker = fm.pick_file("Zones", types=[".geojson", ".gpkg"])
picker.path        # after the upload or the path
```

## Clusters to classes

```python
import numpy as np

clusters = np.array([[0, 0, 1], [1, 2, 2]])
matcher = fm.match_classes(clusters, ["roof", "tree", "road"], bounds=(-71.11, 42.37, -71.10, 42.38),
                           preset={0: "roof", 1: "tree", 2: "road"}, auto_accept=True)
matcher.mapping
```

Clusters are a GeoDataFrame with a `cluster` column, or an array with `bounds`. `mapping` is `None` until every cluster has a class.
A GeoTIFF path of cluster numbers also works. It needs `fancymaps[raster]`.

| Argument | Effect |
|---|---|
| `title` | heading |
| `on_confirm` | adds a "Confirm" button that calls it with `{cluster: class}`. `matcher.confirm()` does the same |
| `layers` | layers drawn below the clusters |
| `basemap` | background, for example `"satellite"`. The controls offer the others |

```python
matcher = fm.ClassMatcher(clusters, ["roof", "tree", "road"], bounds=(-71.11, 42.37, -71.10, 42.38),
                          title="Roof clusters", on_confirm=print, basemap="satellite")
matcher.widget()
```
