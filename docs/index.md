---
title: fancymaps
headline: "Interactive maps in one HTML page"
lead: "Polygons, hexagons, points and lines with statistics panels, colour by, legend and 3D."
start: getting-started/installation/
examples: examples/cambridge/
map: examples/cambridge_result.html
art: "Tilted map of Cambridge with population hexagons, buildings and a histogram panel"
steps:
  - title: Layers
    text: "Tables or a GeoHierarchy."
    code: "Hexagons()"
  - title: Panels
    text: "Statistics, distribution, correlation, ranking."
    code: "fancymaps.panels"
  - title: Save
    text: "A page or a folder for any static host."
    code: "Map.save()"
install: |
  pip install "fancymaps @ git+https://github.com/CityScope/fancymaps.git"
usage: |
  from fancymaps import Hexagons, Map
  
  m = Map().add(Hexagons(cells, color="people"))
  m.controls(["people"]).save("map.html")
---
