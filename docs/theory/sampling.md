# Sampling

The page computes statistics on a sample of cells, not on all of them.

## Estimator

Cell \(i\) in the sample stands for the weight \(w_i\) (people, area):

\[\hat\mu = \frac{\sum_i w_i x_i}{\sum_i w_i}\]

This is a weighted estimator in the sense of [Horvitz and Thompson](references.md#horvitz).

## Area sample

`sampling.area.area_sample`: large cells are taken with certainty; the rest are grouped by the ranks of their columns, one row per group. `calibrate` then finds weights near the start ones, \(w^0\), with the wanted means \(\bar X\) ([Deville and Särndal](references.md#deville)):

\[\min_w \sum_i \frac{(w_i - w^0_i)^2}{w^0_i} \quad\text{s.t.}\quad \sum_i w_i x_i = \bar X \sum_i w^0_i,\; l w^0_i \le w_i \le u w^0_i\]

with \(l = 0.25\), \(u = 4\).

## Smallest sample

`sampling.quadrature.pick`: any mean of \(c\) columns over many cells equals a weighted mean of at most \(c+1\) of them (Carathéodory). Cells are added until every mean is within a tolerance, the weights solved by non-negative least squares ([Lawson and Hanson](references.md#lawson)).

## Nested samples

`sampling.nested.build_nested` does this per unit of each level, coarsest first, reusing chosen cells.

## Error

For a simple random sample of \(n\) rows the standard error of a mean is about \(\sigma / \sqrt{n_\text{eff}}\), with [Kish](references.md#kish)'s

\[n_\text{eff} = \frac{(\sum_i w_i)^2}{\sum_i w_i^2}\]

The samples above are not random: `pick` and `build_nested` return the largest error of the means they keep. Quantiles and correlations are not bounded.
