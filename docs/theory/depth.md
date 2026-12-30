# Depth, terrain and resampling

## Depth on the screen

A vertex at longitude, latitude and depth \(d\) is drawn at height

\[ z = g - e_d \, d \]

where \(g\) is the height of the raised ground (0 without terrain) and \(e_d\) the depth exaggeration. Below sea level, \(g = 0\). Terrain exaggeration changes \(g\), not depths. In 2D, \(z = 0\).

On raised ground, vertices are added about every 8 pixels along lines and edges, with the depth interpolated. Surfaces are filled in narrow slices along their longer side.

## Widths in metres

A width of \(w\) metres is \(w \, 2^Z / (78271.5 \cos\varphi)\) pixels at zoom \(Z\), with \(\varphi\) the middle latitude of the layer.

The layers below the ground are drawn over the map with opacity \(t\), the ground transparency. Over flat colour this equals seeing them through a ground of transparency \(t\).

## Dipping plane

For a top edge at depth \(z_t\), a lower depth \(z_b\) and a dip \(\delta\), the lower edge is the top edge moved horizontally by

\[ h = \frac{z_b - z_t}{\tan \delta} \]

towards the dip azimuth. The default azimuth is the strike of the line from its first to its last point plus 90°. Distances are computed in the local UTM zone.

## Section

With the line from \(A\) to \(B\), local metres \(p\) from \(A\) and unit vector \(u\) along the line,

\[ s = p \cdot u, \qquad o = u \times p \]

Features with \(0 \le s \le |AB|\) and \(|o| \le\) width are shown. Edges with \(o\) of both signs are cut at \(o = 0\), with depth interpolated. Local metres use an equirectangular projection at the latitude of \(A\).

## Raster resampling

The map is in [web Mercator](references.md#snyder), where north is

\[ y = R \ln \tan\left(\frac{\pi}{4} + \frac{\varphi}{2}\right) \]

An array on a regular grid of longitude and latitude is resampled so that its rows are even in \(y\), taking the nearest pixel. GeoTIFF files are reprojected with bilinear sampling, or nearest for classes.
