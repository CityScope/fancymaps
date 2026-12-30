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
| `Points` | points |
| `Lines` | lines |

| Panel (`fancymaps.panels`) | Shows |
|---|---|
| `StatsPanel` | statistics of the view |
| `Distribution` | histogram of a column |
| `Correlation` | relation between columns |
| `Ranking` | areas in order |
| `Controls` | colour by and switches |
| `Legend` | colour scale, name and colour of every layer; added by itself |

Colour scales: `fancymaps.ColorBy`. Cards on click: [popups](../popups.md). Area in a notebook: `fancymaps.AreaPicker`.

**Languages.** The language button offers only the languages that have every text of the map. Translations of the map's own texts: `Map(texts={"es": {"Schools": "Escuelas"}})`; the texts it needs: `m.own_texts()`.
