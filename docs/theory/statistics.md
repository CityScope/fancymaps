# Statistics

Computed in the page by `frontend/math.js`, on the sample weights.

## Mean and quantiles

\[\bar x = \frac{\sum w_i x_i}{\sum w_i}, \qquad Q(q) = \min\{v : \textstyle\sum_{x_i \le v} w_i \ge q \sum w_i\}\]

`mean`, `quantiles`, `median`.

## Correlation

Weighted Pearson (`corr`, at least 10 rows):

\[r_{ab} = \frac{\sum w (a-\bar a)(b-\bar b)}{\sqrt{\sum w (a-\bar a)^2 \sum w (b-\bar b)^2}}\]

Holding \(z\) constant (`partial`):

\[r_{ab \cdot z} = \frac{r_{ab} - r_{az} r_{bz}}{\sqrt{(1-r_{az}^2)(1-r_{bz}^2)}}\]

A correlation between areas is not one between people, and is not causal.

## Held-out gain

`frontend/math_heldout.js`: how much a variable \(v\) improves a prediction of the target \(y\) beyond a control \(c\).

- \(f(c)\), \(g(v)\): cubic B-splines ([de Boor](references.md#deboor)).
- Fit: ridge regression ([Hoerl and Kennard](references.md#hoerl)).
- 5 folds of whole H3 blocks, so neighbours are not on both sides ([Roberts](references.md#roberts)).
- Gain \(= R^2_\text{held}[f(c) + g(v)] - R^2_\text{held}[f(c)]\).

\[R^2_\text{held} = 1 - \frac{\sum w (y - \hat y)^2}{\sum w (y - \bar y)^2}\]
