# Tiles and zoom

## Web Mercator

Longitude \(\lambda\), latitude \(\varphi\) (radians), \(R = 6378137\) m ([Snyder](references.md#snyder), [Battersby](references.md#battersby)):

\[x = R\lambda, \qquad y = R \ln\tan\left(\frac{\pi}{4} + \frac{\varphi}{2}\right)\]

Lengths are stretched by \(1/\cos\varphi\), areas by \(1/\cos^2\varphi\): measure in a metric CRS.

## Zoom levels

Zoom \(z\) splits the world into \(2^z \times 2^z\) tiles ([OGC](references.md#ogc)). Tile of a point:

\[i = \left\lfloor \frac{\lambda + \pi}{2\pi} 2^z \right\rfloor, \qquad j = \left\lfloor \left(1 - \frac{y}{\pi R}\right) 2^{z-1} \right\rfloor\]

Ground size of a pixel, 256 px tiles (MapLibre zooms use 512 px: half):

\[\text{m/px} = \frac{2\pi R \cos\varphi}{256 \cdot 2^z}\]

Tiles are [vector tiles](references.md#mvt) in a [PMTiles](references.md#pmtiles) archive: `tiles.pmtiles.generate_pmtiles_from_geoparquet`.

## One level per zoom

`tiles.resolution.assign_resolutions` gives each level of a hierarchy a zoom range. With median size \(s_k\) of level \(k\), the edge between two levels is the midpoint of \(\log_{10} s\), mapped linearly onto the zooms.

## H3

A hexagonal grid of 16 resolutions; each cell has about 7 children ([H3](references.md#h3), [Sahr](references.md#sahr)). The area falls about 7 times per resolution. `Hexagons` draws the cells, `sampling.nested.h3_parent` finds parents.

## Simplification

Outlines are reduced to a tolerance \(\varepsilon\): a vertex is dropped while the line stays within \(\varepsilon\) of it ([Douglas and Peucker](references.md#douglas); [Visvalingam and Whyatt](references.md#visvalingam) remove by area instead). `tiles.buildings.building_table` simplifies footprints to 0.8 m.
