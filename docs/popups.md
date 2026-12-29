# Popups

`fancymaps.Popup` is the card a click opens. Give it to `Polygons(..., popup=...)` (or any layer), or to `HierarchyMap.configure_level(..., popup_js=...)`. `popup_fields`, raw `popup_js` and `FancyMaps.popup.card/show/attach` work as before.

## Options

```python
popup = fancymaps.Popup(title_column="name", hero="rent", tiles=["people"],
                        columns=["rent", "people", "temperature"], labels={"rent": "Rent"},
                        groups={"Weather": "temperature"}, percentiles=("view", "all"),
                        style={"--cp-head": "#333"}, css_class="mine")
fancymaps.Map().add(fancymaps.Polygons(areas, color="rent", popup=popup)).save("map.html")
```

`sections` sets which of `head`, `hero`, `tiles`, `stats` appear, and their order. `"all"` percentiles need `popup.fit(table)` (layers do it themselves).

CSS variables: `--cp-head`, `--cp-head-ink`, `--cp-ink`, `--cp-width`, `--cp-font`, `--cp-radius`, `--cp-bar`, `--cp-accent`, `--cp-group`, `--cp-gradient`, `--cp-list-height`.

## Own section

A JavaScript function `(ctx, kit)` returning html: `ctx.row`, `ctx.label(k)`, `ctx.value(k)`, `ctx.rank(k)`; `kit.esc`, `kit.tile`, `kit.bar`.

```python
popup.section("note", "function(ctx, kit){ return '<p>' + ctx.value('temperature') + ' °C</p>'; }", position=1)
```

## Own card

```python
popup.whole_card("function(ctx, kit){ return kit.head(ctx.row.name, 'Cambridge'); }")
```

## In JavaScript

```js
FancyMaps.popup.kit.render(properties, {title: 'Cell', sections: ['head', 'stats', myFunction], percentiles: ['view'], texts: {}});
```

`FancyMaps.popup.kit` also holds the parts: percentiles, bars, tiles, lists, highlight, parent level, late columns, open and close.
