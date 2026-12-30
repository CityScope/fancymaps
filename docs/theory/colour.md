# Colour

## Scale

`ColorBy` maps a value \(v\) to a ramp by

\[t = \operatorname{clip}\left(\frac{v - a}{b - a}, 0, 1\right)\]

with linear RGB interpolation between ramp colours. By default \(a, b\) are the 2nd and 98th percentiles, so outliers do not flatten the map.

## Classes

The scale is continuous (unclassed). Text values get one colour each. Class methods change what a choropleth shows ([Brewer and Pickle](references.md#brewer)); ramp choice follows [ColorBrewer](references.md#colorbrewer) (default: red, yellow, green).

## Histograms

`frontend/math.js`: equal-width bins between the weighted 2nd and 98th percentiles; end bins take the rest.

## Limits

With limits \(L_1 < \dots < L_n\) the stops are \(v_0, L_1, \dots, L_n, v_{n+1}\), where \(v_0\) and \(v_{n+1}\) are the ends of the domain, moved outwards by half its width when a limit is not inside. Stop \(i\) takes the colour at \(i / (n + 1)\) of a ramp from blue through yellow to orange-red, reversed when lower values are worse. Colour is linear between stops. Blue, yellow and orange-red stay apart with the common forms of colour blindness.
