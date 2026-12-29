/* The numbers the panels need: weighted means, quantiles, correlations, bins. No page objects, so it also runs in node or a worker. */
(function (root) {
  'use strict';
  const F = root.FancyMaps = root.FancyMaps || {};
  const M = F.math = {};
  const good = (v, w) => v != null && v === v && w > 0;

  /** Weighted mean of the values that exist; NaN when none. */
  M.mean = (values, weights, rows) => {
    let s = 0, t = 0;
    for (const i of rows || values.keys()) {
      const v = values[i], w = weights ? weights[i] : 1;
      if (good(v, w)) { s += v * w; t += w; }
    }
    return t > 0 ? s / t : NaN;
  };
  M.sum = (values, rows) => {
    let s = 0;
    for (const i of rows || values.keys()) if (values[i] === values[i] && values[i] != null) s += values[i];
    return s;
  };
  /** Positions that have a value and a weight, ordered by value. */
  const ordered = (values, weights, rows) => {
    const out = [];
    for (const i of rows || values.keys()) if (good(values[i], weights ? weights[i] : 1)) out.push(i);
    return out.sort((a, b) => values[a] - values[b]);
  };
  /** Weighted quantiles (first value at which the running weight reaches q of the total). */
  M.quantiles = (values, weights, qs, rows) => {
    const order = ordered(values, weights, rows);
    const total = order.reduce((s, i) => s + (weights ? weights[i] : 1), 0);
    const out = [];
    let cum = 0, k = 0;
    for (const q of qs) {
      while (k < order.length && cum + (weights ? weights[order[k]] : 1) < q * total) { cum += weights ? weights[order[k]] : 1; k++; }
      out.push(order.length ? values[order[Math.min(k, order.length - 1)]] : NaN);
    }
    return out;
  };
  M.median = (values, weights, rows) => M.quantiles(values, weights, [0.5], rows)[0];

  /** Weighted Pearson correlation over the rows where both exist: {r, n} or null (under 10 rows or no spread). */
  M.corr = (a, b, w, rows) => {
    let sw = 0, sa = 0, sb = 0, n = 0;
    const use = [];
    for (const i of rows || a.keys()) {
      const wi = w ? w[i] : 1;
      if (!good(a[i], wi) || !good(b[i], wi)) continue;
      use.push(i); sw += wi; sa += wi * a[i]; sb += wi * b[i]; n++;
    }
    if (n < 10) return null;
    const ma = sa / sw, mb = sb / sw;
    let saa = 0, sbb = 0, sab = 0;
    for (const i of use) {
      const wi = w ? w[i] : 1, da = a[i] - ma, db = b[i] - mb;
      saa += wi * da * da; sbb += wi * db * db; sab += wi * da * db;
    }
    return saa > 0 && sbb > 0 ? { r: sab / Math.sqrt(saa * sbb), n } : null;
  };
  /** Correlation of a and b holding z constant (partial correlation). */
  M.partial = (a, b, z, w, rows) => {
    const rows3 = [];
    for (const i of rows || a.keys()) if (z[i] === z[i] && z[i] != null && a[i] === a[i] && b[i] === b[i] && a[i] != null && b[i] != null) rows3.push(i);
    const ab = M.corr(a, b, w, rows3), az = M.corr(a, z, w, rows3), bz = M.corr(b, z, w, rows3);
    if (!ab || !az || !bz) return null;
    const den = Math.sqrt((1 - az.r * az.r) * (1 - bz.r * bz.r));
    return den > 1e-6 ? { r: (ab.r - az.r * bz.r) / den, n: ab.n } : null;
  };

  /** Edges of `n` equal bins between the 2nd and 98th weighted percentile (the ends take what lies beyond). */
  M.edges = (values, weights, n, rows) => {
    let [lo, hi] = M.quantiles(values, weights, [0.02, 0.98], rows);
    if (!(hi > lo)) [lo, hi] = M.quantiles(values, weights, [0, 1], rows);
    if (!(lo === lo)) [lo, hi] = [0, 1];
    if (!(hi > lo)) hi = lo + 1;
    return Array.from({ length: n + 1 }, (_, k) => lo + (k * (hi - lo)) / n);
  };
  M.binOf = (edges, v) => {
    let k = 0;
    while (k < edges.length - 2 && v >= edges[k + 1]) k++;
    return k;
  };
  /** Total of `amount` per bin of `values`: {sums, total}. */
  M.histogram = (values, amount, edges, rows) => {
    const sums = new Array(edges.length - 1).fill(0);
    let total = 0;
    for (const i of rows || values.keys()) {
      const v = values[i], a = amount[i];
      if (v == null || v !== v || a == null || a !== a) continue;
      sums[M.binOf(edges, v)] += a; total += a;
    }
    return { sums, total };
  };
  /** Mean or median of y in `n` groups of x with equal weight: [{x, y, w, lo, hi}]. */
  M.curve = (x, y, weights, n, rows, median) => {
    const order = ordered(x, weights, rows).filter((i) => y[i] === y[i] && y[i] != null);
    const total = order.reduce((s, i) => s + weights[i], 0);
    const groups = Array.from({ length: n }, () => []);
    let cum = 0;
    for (const i of order) {
      groups[Math.min(n - 1, Math.floor(((cum + weights[i] / 2) / total) * n))].push(i);
      cum += weights[i];
    }
    return groups.filter((g) => g.length).map((g) => ({
      x: M.mean(x, weights, g), y: median ? M.median(y, weights, g) : M.mean(y, weights, g),
      w: g.reduce((s, i) => s + weights[i], 0), lo: x[g[0]], hi: x[g[g.length - 1]],
    }));
  };
  /** About `n` round tick values from lo to hi. */
  M.ticks = (lo, hi, n) => {
    const span = hi - lo || 1, raw = span / (n || 5), mag = Math.pow(10, Math.floor(Math.log10(raw)));
    const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => s >= raw);
    const out = [];
    for (let v = Math.ceil(lo / step) * step; v <= hi + step * 1e-9; v += step) out.push(+v.toFixed(10));
    return out;
  };
})(typeof window !== 'undefined' ? window : globalThis);
