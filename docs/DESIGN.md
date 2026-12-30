# Design of fancymaps

Interactive maps of any spatial data in one HTML page or a folder: polygons, hexagons, circles, buildings, points and lines, with panels (statistics, correlation, distribution, ranking), colour by, legend, controls, basemap and 3D. It knows nothing about transit, census or any country.

## Layers of packages

`geohierarchy` (areas, H3, resampling, geocoding; no maps) < `fancymaps` (maps).
Dependencies only point down. fancymaps draws results computed by the caller (plain dictionaries and tables).

## Python modules

| Module | Purpose |
|---|---|
| `fancymaps.map` | `Map`: the object a user builds: `Map(center, basemap).add(layer).add(panel).save(path)`; also shows itself in a notebook |
| `fancymaps.views` | `View`: named sets of layers and settings |
| `fancymaps.widgets` | notebook file picker and cluster matcher |
| `fancymaps.layers` | what is drawn: `Polygons`, `Hexagons`, `Circles`, `Buildings`, `Points`, `Lines`, `Surface3D`, `Raster`, `Arrows`; each takes a table or a `geohierarchy.GeoHierarchy` and a `ColorBy` |
| `fancymaps.style` | `ColorBy`, colour scales, breaks, legends |
| `fancymaps.tiles` | vector tiles (PMTiles) of any layer, levels per zoom |
| `fancymaps.basemap` | OpenFreeMap vector basemaps by default; satellite and tiles of the caller (`TileBasemap`) on request |
| `fancymaps.sampling` | the stratified sample of cells the browser computes statistics on, and its packing by column |
| `fancymaps.panels` | `StatsPanel`, `Correlation`, `Distribution`, `Ranking`, `Controls`, `Legend`, `ColumnChart`, `Section`: options and payloads in Python, drawing in the browser |
| `fancymaps.aoi` | notebook cells to choose an area: draw it, upload it, or search a place (geocoding from `geohierarchy.geocoding`), then edit or delete it |
| `fancymaps.export` | the download of a process and its map as a zip |

## Browser modules (`fancymaps/frontend`)

One file per topic, each a plain script that adds one name to `window.FancyMaps`: `map`, `basemap`, `layers`, `colorby`, `legend`, `controls`, `views`, `view3d`, `page` (`window.fancymap`), `window`, `column_chart`, `section`, `relief`, `below` (deck.gl), `decode`, `sample`, `stats`, `distribution`, `correlation`, `ranking`, `popup`, `i18n`.

**Hooks.** `FancyMaps.sample.register(name, {inputs, compute, params})` adds a column computed in the browser from sampled columns; when a parameter changes, the column is computed again and every open panel and the colours follow. `FancyMaps.on(event, fn)` tells of `move`, `select`, `params`, `level`, `colorby`. A score of transit service is one such registered column; nothing about it is in this package.

**Panels** are classes with `mount(element)`, `update(state)` and overridable parts (`columns()`, `rows()`, `header()`), so that another package extends them instead of copying them.

## Rules

* Functions of about 100 lines at most, files of about 1000 at most, one topic per file.
* Google docstrings and types on every function; names that say what a thing is.
* No explanatory sentences on the maps: controls explain themselves. Every graph has values or ticks. A colour always has a legend.
* **Texts.** Every text a map shows is one row of `<package>/i18n/texts.csv` (`key,en,es,...`) and nowhere else; code uses the key: `t("stats.title")`. `fancymaps.i18n` merges the tables of all packages in use, writes the one a page needs, and has `python -m fancymaps.i18n check <package>`: missing keys, unused keys, missing languages, and literal texts in the browser code or in a rendered page. A test runs it, so no text can be missed.
* Texts are very brief: docstrings, docs and labels.
* The maps that exist must come out the same after they move to this package.
