/* The chart of the column that colours the map: histogram, category bars, or the cumulative share with its limits. */
(function (root) {
  'use strict';
  const F = root.FancyMaps = root.FancyMaps || {};
  const W = 350, H = 190, L = 40, R = 14, T = 16, B = 26;
  const text = (x, y, s, anchor, weight) => '<text x="' + x + '" y="' + y + '" text-anchor="' + (anchor || 'middle') + '"' + (weight ? ' font-weight="700"' : '') + '>' + F.util.esc(s) + '</text>';
  const grid = (y, label) => '<line x1="' + L + '" x2="' + (W - R) + '" y1="' + y + '" y2="' + y + '" stroke="#8884" />' + text(L - 4, y + 3, label, 'end');
  const svg = (body) => '<svg viewBox="0 0 ' + W + ' ' + H + '" style="width:100%;font:11.5px sans-serif;fill:currentColor">' + body + '</svg>';
  const yTicks = (top, percent) => [0, 0.5, 1].map((t) => grid(H - B - t * (H - B - T), F.util.num(t * top) + (percent ? '%' : ''))).join('');

  class ColumnChart extends F.Panel {
    constructor(options) {
      super(options);
      this.state = { view: 'bars', layer: null, column: null, scale: null };
    }
    mount() {
      this.window = F.window({ role: 'chart', title: this.options.title, dock: 'right' });
      this.element = this.window.body;
      const button = F.bar.add({ role: 'chart', title: F.t(this.options.title), emoji: '📊', click: () => {
        if (this.window.isOpen()) this.window.close(); else { this.window.open(); this.render(); }
      } });
      F.on('colorby', (scale) => this.follow(scale));
      F.on('lang', () => { button.title = F.t(this.options.title); this.render(); });
      F.page.ready.then(() => {
        const layer = this.state.layer || F.page.first();
        if (!this.state.column && layer && F.page.getColor(layer)) this.follow({ ...F.colorby.scale(F.page.scaleSpec(layer, F.page.getColor(layer))), layer });
      });
      if (this.options.open) this.window.open();
      return this;
    }
    follow(scale) {
      this.state.scale = scale;
      this.state.layer = scale.layer || F.page.first();
      this.state.column = scale.key;
      if (this.window.isOpen()) this.render();
    }
    /** [value, weight] of every feature with a value. */
    rows() {
      const { layer, column } = this.state, weight = this.options.weight;
      return F.page.features(layer).map((f) => [f.properties[column], weight ? f.properties[weight] : 1]).filter(([v, w]) => v != null && w > 0);
    }
    render() {
      const s = this.state.scale;
      if (!s || !this.element) return;
      const rows = this.rows(), numeric = !s.categories;
      let title = s.label || F.util.label(s.key);
      if (s.unit && title.endsWith(' ' + s.unit)) title = title.slice(0, -s.unit.length - 1);
      if (s.unit) title += ' (' + s.unit + ')';
      const views = numeric ? '<select data-role="view">' + F.util.options([['bars', F.t('dist.histogram')], ['cumulative', F.t('chart.cumulative')]], this.state.view) + '</select>' : '';
      this.element.innerHTML = '<div style="display:flex;justify-content:space-between;gap:8px;align-items:center"><b>' + F.util.esc(title) + '</b>' + views + '</div>' +
        (!rows.length ? '<div>' + F.util.esc(F.t('common.nodata')) + '</div>' : !numeric ? this.categories(rows, s) : this.state.view === 'cumulative' ? this.cumulative(rows, s) : this.histogram(rows, s)) +
        '<div style="font-size:11px">' + F.util.esc(this.options.weight ? F.util.label(this.options.weight) : F.t('chart.count')) + '</div>';
      this.onChange(['view'], (role, value) => { this.state.view = value; this.render(); });
    }
    categories(rows, s) {
      const sums = {};
      for (const k in s.categories) sums[k] = 0;
      for (const [v, w] of rows) sums[F.colorby.key(v)] = (sums[F.colorby.key(v)] || 0) + w;
      const top = Math.max(...Object.values(sums), 1);
      return Object.entries(sums).map(([k, v]) => '<div style="display:flex;align-items:center;gap:6px;margin:3px 0"><span style="width:90px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">' +
        F.util.esc(F.t((s.labels && s.labels[k]) || k)) + '</span><span style="flex:1"><i style="display:block;height:11px;width:' + (100 * v / top).toFixed(1) + '%;background:' + s.color(k) + '"></i></span><b style="width:42px;text-align:right">' + F.util.num(v) + '</b></div>').join('');
    }
    axis(lo, hi, limits) {
      const x = (v) => L + ((v - lo) / (hi - lo)) * (W - L - R);
      const marks = (limits || []).map((v) => '<line x1="' + x(v) + '" x2="' + x(v) + '" y1="' + T + '" y2="' + (H - B) + '" stroke="currentColor" stroke-dasharray="4 3"/>' + text(x(v), H - B + 22, F.util.num(v), 'middle', true)).join('');
      return { x, body: marks + text(L, H - B + 11, F.util.num(lo), 'start') + text(W - R, H - B + 11, F.util.num(hi), 'end') + text((L + W - R) / 2, H - B + 11, F.util.num((lo + hi) / 2)) };
    }
    range(rows, s) {
      const values = rows.map((r) => r[0]);
      let lo = Math.min(...values), hi = Math.max(...values);
      for (const l of s.limits || []) { lo = Math.min(lo, l); hi = Math.max(hi, l); }
      return [lo, hi > lo ? hi : lo + 1];
    }
    histogram(rows, s) {
      const [lo, hi] = this.range(rows, s), n = this.options.bins, sums = new Array(n).fill(0);
      for (const [v, w] of rows) sums[Math.min(n - 1, Math.floor((v - lo) / (hi - lo) * n))] += w;
      const top = Math.max(...sums), axis = this.axis(lo, hi, s.limits), step = (W - L - R) / n;
      const bars = sums.map((v, i) => '<rect x="' + (L + i * step + 0.5) + '" y="' + (H - B - v / top * (H - B - T)) + '" width="' + (step - 1) + '" height="' + v / top * (H - B - T) + '" fill="' +
        s.color(lo + (i + 0.5) / n * (hi - lo)) + '"><title>' + F.util.num(v) + '</title></rect>').join('');
      return svg(yTicks(top) + bars + axis.body);
    }
    /** Share of the weight at most as large as each value; with limits, "equal or better" and the share at each limit. */
    cumulative(rows, s) {
      const [lo, hi] = this.range(rows, s), low = s.worse === 'low';
      const total = rows.reduce((a, r) => a + r[1], 0);
      const share = (x) => rows.reduce((a, [v, w]) => a + ((low ? v >= x : v <= x) ? w : 0), 0) / total;
      const axis = this.axis(lo, hi, s.limits), y = (p) => H - B - p * (H - B - T);
      const points = Array.from({ length: 61 }, (_, i) => lo + (hi - lo) * i / 60).map((v) => axis.x(v).toFixed(1) + ',' + y(share(v)).toFixed(1)).join(' ');
      const marks = (s.limits || []).map((l) => '<circle cx="' + axis.x(l) + '" cy="' + y(share(l)) + '" r="3.5" fill="currentColor"/>' + text(axis.x(l), T - 5, Math.round(100 * share(l)) + '%', 'middle', true)).join('');
      return svg(yTicks(100, true) + '<polyline fill="none" stroke="currentColor" stroke-width="2" points="' + points + '"/>' + marks + axis.body);
    }
  }
  F.ColumnChart = F.panels.column = ColumnChart;
})(window);
