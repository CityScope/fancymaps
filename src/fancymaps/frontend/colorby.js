/* Colour scales and "Colour by": the same scale colours the panels, the legend and the map layers. */
(function (root) {
  'use strict';
  const F = root.FancyMaps = root.FancyMaps || {};
  const C = F.colorby = F.colorby || {};
  /** Red - yellow - green, low to high. */
  C.RDYLGN = ['#a50026', '#d73027', '#f46d43', '#fdae61', '#fee08b', '#ffffbf', '#d9ef8b', '#a6d96a', '#66bd63', '#1a9850', '#006837'];
  C.CATEGORICAL = ['#2a6fdb', '#e07b1a', '#0072b2', '#d55e00', '#7b4fb3', '#8c6d3f', '#d64f92', '#4a8a96'];

  const rgb = (hex) => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16));
  const hex = (c) => '#' + c.map((v) => Math.round(v).toString(16).padStart(2, '0')).join('');
  /** The colour at t (0..1) of a ramp. */
  C.at = (ramp, t) => {
    const x = Math.max(0, Math.min(1, t)) * (ramp.length - 1), i = Math.min(ramp.length - 2, Math.floor(x));
    const a = rgb(ramp[i]), b = rgb(ramp[i + 1]);
    return hex(a.map((v, k) => v + (b[k] - v) * (x - i)));
  };

  /**
   * Round bin edges near the 2, 20, 40, 60, 80 and 98 % quantiles of sorted numbers: multiples of 1, 2 or 5 times a power of ten;
   * for very uneven positive values 1, 1.5, 2, 3, 5, 7 times a power of ten. Edges that fall together become one.
   */
  C.roundEdges = (sorted) => {
    const last = sorted.length - 1, at = (q) => { const x = q * last, i = Math.floor(x); return sorted[i] + (sorted[Math.min(i + 1, last)] - sorted[i]) * (x - i); };
    const q = [0.02, 0.2, 0.4, 0.6, 0.8, 0.98].map(at), lo = q[0], hi = q[5], clean = (v) => +v.toPrecision(12);
    if (!(hi > lo)) return [clean(+lo.toPrecision(2))];
    const step = (span) => { const m = Math.pow(10, Math.floor(Math.log10(span))); return clean([1, 2, 5, 10].find((k) => k * m >= span * (1 - 1e-9)) * m); };
    const near = (v) => { if (v <= 0) return 0; const m = Math.pow(10, Math.floor(Math.log10(v))); return clean(m * [1, 1.5, 2, 3, 5, 7, 10].reduce((a, k) => (Math.abs(k * m - v) < Math.abs(a * m - v) ? k : a), 1)); };
    let edges, s = step((hi - lo) / 12);
    if (lo >= 0 && hi > 20 * Math.max(at(0.3), 1e-12)) edges = q.map(near);
    else edges = q.map((v, i) => clean((i === 0 ? Math.floor(v / s + 1e-9) : i === 5 ? Math.ceil(v / s - 1e-9) : Math.round(v / s)) * s));
    edges = [...new Set(edges)];
    if (edges.length < 4) { s = step((hi - lo) / 4); edges = []; for (let k = Math.floor(lo / s + 1e-9); (k - 1) * s < hi - s * 1e-9; k++) edges.push(clean(k * s)); }
    return edges;
  };

  /** A value as a category key: 'true', '1', the text itself. */
  C.key = (v) => (v == null || v !== v ? null : String(v));
  /** The colour of v on stops [[value, colour], ...] with increasing values. */
  C.between = (stops, v) => {
    let i = 1;
    while (i < stops.length - 1 && v > stops[i][0]) i++;
    const [a, ca] = stops[i - 1], [b, cb] = stops[i], t = Math.max(0, Math.min(1, (v - a) / (b - a || 1)));
    return hex(rgb(ca).map((x, k) => x + (rgb(cb)[k] - x) * t));
  };

  /**
   * A scale of a column spec {key, domain?: [lo, hi], ramp?, stops?, categories?: {value: colour}|string[], labels?, unit?, digits?, missing?}.
   * The domain defaults to the 2nd and 98th percentile of the values.
   */
  C.scale = (spec, values, weights) => {
    const extra = {};
    for (const k of ['unit', 'digits', 'labels', 'missing', 'limits', 'stops', 'worse']) if (spec[k] != null) extra[k] = spec[k];
    const none = spec.missing;
    if (spec.categories) {
      const map = Array.isArray(spec.categories)
        ? Object.fromEntries(spec.categories.map((v, i) => [v, C.CATEGORICAL[i % C.CATEGORICAL.length]])) : spec.categories;
      return { ...extra, key: spec.key, categories: map, color: (v) => map[C.key(v)] || none || '#999999' };
    }
    const ramp = spec.ramp || C.RDYLGN;
    let domain = spec.domain;
    if (!domain) {
      const edges = values ? F.math.edges(values, weights, 1) : [0, 1];
      domain = [edges[0], edges[1]];
    }
    const t = (v) => (v - domain[0]) / (domain[1] - domain[0] || 1);
    return { ...extra, key: spec.key, domain, ramp, t,
      color: (v) => (v == null || v !== v ? none || '#cccccc' : spec.stops ? C.between(spec.stops, v) : C.at(ramp, t(v))) };
  };

  /** A maplibre paint expression of the scale, reading a property or a feature state. */
  C.expression = (scale, read) => {
    const input = read || ['get', scale.key];
    if (scale.categories) return ['match', ['to-string', input], ...Object.entries(scale.categories).flat(), scale.missing || '#999999'];
    const [lo, hi] = scale.domain, n = scale.ramp.length - 1;
    const stops = scale.stops ? scale.stops.flat() : scale.ramp.flatMap((c, i) => [lo + ((hi - lo || 1) * i) / n, c]);
    return ['case', ['==', input, null], scale.missing || '#cccccc', ['interpolate', ['linear'], ['to-number', input], ...stops]];
  };
  /** Opacity between `low` and `base` following a column (15th to 85th percentile), contrast 0..1. */
  C.opacity = (domain, read, base, contrast) => {
    const floor = base * (1 - 0.95 * contrast);
    return ['interpolate', ['linear'], ['to-number', read, domain[0]], domain[0], floor, domain[1] > domain[0] ? domain[1] : domain[0] + 1, base];
  };
  /** Colours the fill / circle / line layers of a map by the scale. */
  C.paint = (map, layers, scale) => {
    const prop = { fill: 'fill-color', circle: 'circle-color', line: 'line-color', symbol: 'icon-color', 'fill-extrusion': 'fill-extrusion-color' };
    for (const id of layers) {
      const layer = map.getLayer(id);
      if (layer && prop[layer.type]) map.setPaintProperty(id, prop[layer.type], C.expression(scale));
    }
    F.emit('colorby', scale);
  };
})(typeof window !== 'undefined' ? window : globalThis);
