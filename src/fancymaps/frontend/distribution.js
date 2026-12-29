/* Distribution: how the weight is spread over the bins of a column (bars), or the mean of one column along groups of another (curve), for one or two areas. */
(function (root) {
  'use strict';
  const F = root.FancyMaps = root.FancyMaps || {};
  const SIDES = root.__SIDES;

  class Distribution extends F.Panel {
    constructor(options) {
      super(options);
      const o = this.options;
      this.state = { by: (o.values || [])[0], of: (o.weights || [])[0], agg: o.aggregate || 'mean', view: o.view || 'histogram', compare: '' };
    }
    /** Columns offered: {values, weights}; computed columns of the sample are values too. */
    columns() {
      const extra = F.sample.computed().map((c) => c.name).filter((n) => !this.options.values.includes(n));
      return { values: [...this.options.values, ...extra], weights: this.options.weights };
    }
    label(key) {
      const own = F.sample.computed().find((c) => c.name === key);
      const text = this.labels[key] || (own && own.label !== key && own.label);
      return text ? F.t(text) : F.util.label(key);
    }
    template() {
      const pairs = (list) => list.map((k) => [k, this.label(k)]);
      const s = this.state, cols = this.columns();
      const names = { histogram: F.t('dist.histogram'), curve: F.t('dist.curve') };
      const views = (this.options.views || []).map((v) => [v, names[v]]);
      return '<div class="fm-row">' + (views.length > 1 ? this.select('view', F.t('common.show'), views, s.view) : '') +
        this.select('by', F.t('dist.binned'), pairs(cols.values), s.by) + '</div><div class="fm-row">' +
        this.select('of', F.t('dist.by'), pairs(cols.weights), s.of) +
        this.select('agg', F.t('agg.label'), [['mean', F.t('agg.mean')], ['median', F.t('agg.median')]], s.agg) +
        this.compareSelect(F.t('dist.compare'), s.compare) +
        '</div><div class="fm-summary" data-role="summary"></div><div data-role="bars"></div>';
    }
    bind() {
      this.bindCompare();
      this.onChange([...(this.$('view') ? ['view'] : []), 'by', 'of', 'agg', 'compare'], (role, value) => { this.state[role] = value; this.render(); });
    }
    /** The series to draw: column, amount and dataset of each side. A subclass can return other columns. */
    series() {
      const side = (data) => ({ by: this.state.by, of: this.state.of, data, rows: data.rows(), label: data.label });
      const other = F.compare.get(this.state.compare);
      return [F.compare.main(), other].filter((d) => d && d.column(this.state.by) && d.column(this.state.of)).map(side);
    }
    subscribe() {
      F.on('compare', () => {
        if (!this.element) return;
        this.fill('compare', F.compare.options(), this.state.compare);
        if (this.visible()) this.render();
      });
    }
    /** Edges of the bins (the same for every side). */
    bins(by, rows) {
      const fixed = (this.options.edges || {})[by];
      return fixed || F.math.edges(F.sample.column(by), F.sample.weight(), this.options.bins || 11, rows);
    }
    binLabels(edges, fixed) {
      const n = edges.length - 1, short = (v) => (Math.abs(v) < 1000 ? String(+v.toFixed(2)) : F.util.int(v));
      const text = (k) => {
        if (fixed && edges[k + 1] - edges[k] < 0.01) return short(edges[k]);   // a bin of one value (zero, say)
        const lo = fixed && k > 0 && edges[k] - edges[k - 1] < 0.01 ? edges[k - 1] : edges[k];
        return short(lo) + (k === n - 1 && !fixed ? '+' : '–' + short(edges[k + 1]));
      };
      return Array.from({ length: n }, (_, k) => text(k));
    }
    /** The colour of bin k: fixed edges keep the two ramp ends unused, else first and last take them. */
    binColour(edges, k, fixed) {
      const n = edges.length - 1;
      const own = (this.options.colors || {})[this.state.by];
      if (own) return own[k];
      const t = fixed ? (k + 1) / (n + 1) : n > 1 ? k / (n - 1) : 0;
      return F.colorby.at(F.colorby.RDYLGN, t);
    }
    /** Figures of one side: the total distributed and the weighted mean or median of the binned column. */
    figures(s) {
      const x = s.data.column(s.by), amount = s.data.column(s.of);
      const fn = this.state.agg === 'median' ? F.math.median : F.math.mean;
      return { total: F.math.sum(amount, s.rows), level: fn(x, amount, s.rows) };
    }
    summary(series) {
      const esc = F.util.esc, word = F.t(this.state.agg === 'median' ? 'agg.median' : 'agg.mean');
      const figs = series.map((s) => this.figures(s));
      if (series.length === 1) {
        const level = F.t('dist.level', { agg: word, by: esc(this.label(this.state.by)), of: esc(this.label(this.state.of)) });
        return '<span>' + F.t('common.total') + '</span> <span>' + esc(this.label(this.state.of)) + '</span>' + this.info(this.state.of) + ': <b data-role="total">' + F.util.int(figs[0].total) + '</b><br>' +
          '<span>' + level + '</span>: <b data-role="level">' + F.util.num(figs[0].level) + '</b>';
      }
      return __sidesTable(series.map((s) => esc(s.label)), figs.map((f) => f.total), figs.map((f) => f.level), esc(this.label(this.state.of)), esc(this.label(this.state.by)));
    }
    render() {
      if (!F.sample.size() || !F.sample.column(this.state.by)) return;
      const series = this.series();
      this.$('summary').innerHTML = this.summary(series);
      this.$('bars').innerHTML = this.state.view === 'curve' ? this.curve(series) : this.histogram(series);
    }
    /** {labels, binOf, edges, fixed}: the column's fixed bins, else bins between the 2nd and 98th percentile of the weight. */
    binning(s) {
      if ((this.options.edges || {})[s.by]) {
        const edges = this.bins(s.by, s.rows);
        return { edges, fixed: true, labels: this.binLabels(edges, true), binOf: (v) => F.math.binOf(edges, v) };
      }
      const column = s.data.column(s.by), weight = s.data.weight(), rows = s.rows ? Array.from(s.rows) : Array.from({ length: column.length }, (_, i) => i);
      const bins = __quantileBins(rows.map((i) => column[i]), rows.map((i) => weight[i]), this.options.bins || 11);
      return { edges: new Array(bins.labels.length + 1), fixed: false, labels: bins.labels, binOf: bins.binOf };
    }
    histogram(series) {
      const bins = this.binning(series[0]);
      const hists = series.map((s) => {
        const x = s.data.column(s.by), amount = s.data.column(s.of), sums = new Array(bins.labels.length).fill(0);
        let total = 0;
        for (const i of s.rows || x.keys()) {
          if (!Number.isFinite(x[i]) || !(amount[i] > 0)) continue;
          sums[bins.binOf(x[i])] += amount[i]; total += amount[i];
        }
        return { sums, total };
      });
      const two = hists[1];
      return __distBars({ labels: bins.labels, sums: hists[0].sums, total: hists[0].total, secSums: two && two.sums, totalSec: two && two.total,
        colour: (k) => this.binColour(bins.edges, k, bins.fixed), attr: (k) => ' data-bin="' + k + '" data-sum="' + hists[0].sums[k] + '"' });
    }
    /** Mean (or median) of the distributed column is replaced here by the mean of `of` per group of `by`, with axes and ticks. */
    curve(series) {
      const median = this.state.agg === 'median';
      const lines = series.map((s) => F.math.curve(s.data.column(s.by), s.data.column(s.of), s.data.weight(), 10, s.rows, median));
      const all = lines.flat();
      if (!all.length) return '';
      const ext = (key) => [Math.min(...all.map((p) => p[key])), Math.max(...all.map((p) => p[key]))];
      const [x0, x1] = ext('x'), ys = ext('y'), y0 = Math.min(0, ys[0]), y1 = ys[1] > y0 ? ys[1] : y0 + 1;
      const W = 540, H = 280, L = 56, B = 40, T = 10, R = 16;
      const px = (x) => L + ((x - x0) / (x1 - x0 || 1)) * (W - L - R), py = (y) => H - B - ((y - y0) / (y1 - y0)) * (H - B - T);
      let svg = '<svg viewBox="0 0 ' + W + ' ' + H + '" style="width:100%;font:11px sans-serif;fill:#444">';
      for (const t of F.math.ticks(y0, y1, 5)) svg += '<line x1="' + L + '" x2="' + (W - R) + '" y1="' + py(t) + '" y2="' + py(t) + '" stroke="#e5e8eb"/><text x="' + (L - 5) + '" y="' + (py(t) + 4) + '" text-anchor="end">' + F.util.num(t) + '</text>';
      for (const t of F.math.ticks(x0, x1, 6)) svg += '<line x1="' + px(t) + '" x2="' + px(t) + '" y1="' + (H - B) + '" y2="' + (H - B + 4) + '" stroke="#888"/><text x="' + px(t) + '" y="' + (H - B + 16) + '" text-anchor="middle">' + F.util.num(t) + '</text>';
      lines.forEach((pts, i) => {
        svg += '<polyline fill="none" stroke="' + SIDES[i] + '" stroke-width="2" points="' + pts.map((p) => px(p.x).toFixed(1) + ',' + py(p.y).toFixed(1)).join(' ') + '"/>';
        for (const p of pts) svg += '<circle cx="' + px(p.x).toFixed(1) + '" cy="' + py(p.y).toFixed(1) + '" r="3.5" fill="' + SIDES[i] + '"><title>' + F.util.num(p.x) + ' · ' + F.util.num(p.y) + '</title></circle>';
      });
      return svg + '<text x="' + (L + W - R) / 2 + '" y="' + (H - 5) + '" text-anchor="middle">' + F.util.esc(this.label(series[0].by)) + '</text></svg>' +
        '<div style="font-size:11px;color:#444"><b>' + F.util.esc(this.label(series[0].of)) + '</b></div>';
    }
  }
  F.Distribution = F.panels.distribution = Distribution;
})(typeof window !== 'undefined' ? window : globalThis);
