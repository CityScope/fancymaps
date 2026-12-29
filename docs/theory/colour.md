# Colour

## Scale

`ColorBy` maps a value \(v\) to a ramp by

\[t = \operatorname{clip}\left(\frac{v - a}{b - a}, 0, 1\right)\]

with linear RGB interpolation between ramp colours. By default \(a, b\) are the 2nd and 98th percentiles, so outliers do not flatten the map.

## Classes

The scale is continuous (unclassed). Text values get one colour each. Class methods change what a choropleth shows ([Brewer and Pickle](references.md#brewer)); ramp choice follows [ColorBrewer](references.md#colorbrewer) (default: red, yellow, green).

## Histograms

`frontend/math.js`: equal-width bins between the weighted 2nd and 98th percentiles; end bins take the rest.
