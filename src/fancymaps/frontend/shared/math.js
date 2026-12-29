/* Functions of the panels shared by every map (globals: pages call them by these names). */
//__PART 0
function __weightedMean(values, weights) {
  var num = 0, den = 0;
  for (var i = 0; i < values.length; i++) {
    var v = values[i], w = weights[i];
    if (v == null || w == null || isNaN(v) || isNaN(w) || w < 0) continue;
    num += v * w; den += w;
  }
  return den > 0 ? num / den : NaN;
}

function __weightedMedian(values, weights) {
  var pairs = [];
  for (var i = 0; i < values.length; i++) {
    var v = values[i], w = weights[i];
    if (v == null || w == null || isNaN(v) || isNaN(w) || w < 0) continue;
    pairs.push([v, w]);
  }
  if (!pairs.length) return NaN;
  pairs.sort(function(a, b) { return a[0] - b[0]; });
  var total = pairs.reduce(function(s, p) { return s + p[1]; }, 0);
  var cum = 0, cutoff = total / 2;
  for (var j = 0; j < pairs.length; j++) {
    cum += pairs[j][1];
    if (cum >= cutoff) return pairs[j][0];
  }
  return pairs[pairs.length - 1][0];
}

//__PART 1
function __fmt(n) { return n.toLocaleString(undefined, {maximumFractionDigits: 0}); }
//__PART 2
function __niceTicks(min, max, n) {
  if (max <= min) return [min];
  var ticks = [];
  for (var i = 0; i <= n; i++) ticks.push(min + (max - min) * i / n);
  return ticks;
}

function __arrMin(arr) {
  // NOT `Math.min.apply(null, arr)` -- that throws "Maximum call stack size
  // exceeded" once `arr` has more than a few tens of thousands of elements
  // (a real H3 grid easily does), which used to silently abort
  // renderRegression() right after regSummary's R^2 text was already set
  // but before the SVG plot was ever built -- exactly the "shows R^2, no
  // graph" bug this loop fixes (2026-08-12).
  var m = Infinity;
  for (var i = 0; i < arr.length; i++) { if (arr[i] < m) m = arr[i]; }
  return m;
}

function __arrMax(arr) {
  var m = -Infinity;
  for (var i = 0; i < arr.length; i++) { if (arr[i] > m) m = arr[i]; }
  return m;
}

