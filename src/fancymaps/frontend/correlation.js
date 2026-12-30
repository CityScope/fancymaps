/* Correlation: plain or controlled correlations of the sample with a target, stored results (pycensus.stats.controlled shape) or the same computed live,
   the effect by place with its map, and a comparison with another dataset. */
(function (root) {
  'use strict';
  const F = root.FancyMaps = root.FancyMaps || {};
  const PEOPLE = /(^|_)(density|population|pop|people|residents|workplaces)(_|$)/, SHARES = /share|rate|per_capita|percent/;
  const HELD = ['local', 'gain', 'influence'];

  class Correlation extends F.Panel {
    constructor(options) {
      super(options);
      this.state = { target: (this.options.targets || [])[0], measure: '', query: '', selected: null, compare: '' };
      this.live = {};   // slot -> {key, result, progress}
      this.version = 0;
    }
    /** Whether a column counts people or things: it never sets the scale of the bars. */
    isCount(name) {
      return (this.options.countColumns || []).includes(name) || (!SHARES.test(name) && PEOPLE.test(name));
    }
    targets() {
      const extra = F.sample.computed().map((c) => c.name).filter((n) => !this.options.targets.includes(n));
      return [...this.options.targets, ...extra];
    }
    /** The stored result of a dataset; none for a column computed in the page. */
    stored(data) {
      if (F.sample.isComputed(this.state.target)) return null;
      const all = data.own ? this.options.results : data.results;
      return (all || {})[this.state.target] || null;
    }
    /** Whether held-out figures can be computed here. */
    canLive() { return !!(this.options.live && this.options.control && F.sample.ids()); }
    /** The variables a live result tries. */
    liveColumns(data) {
      const skip = [this.state.target, this.options.control, this.options.weight || F.sample.weightName()];
      return this.options.columns.filter((c) => !skip.includes(c) && data.column(c));
    }
    /** The result to read for a dataset: stored, else computed (null until it arrives). */
    result(data) {
      const stored = this.stored(data);
      if (stored || !this.canLive() || !HELD.includes(this.state.measure)) return stored;
      const slot = data.own ? 'main' : 'other', rows = data.rows();
      const key = [this.name, slot, data.key, this.state.target, rows.length, rows[0], rows[rows.length - 1], this.version].join('|');
      const have = this.live[slot];
      if (have && have.key === key) return have.result;
      const job = this.live[slot] = { key, result: null, progress: 0 };
      F.live.run(slot, key, () => this.liveInput(data, rows), (p) => { job.progress = p; this.showProgress(); }).then((result) => {
        if (result === undefined || this.live[slot] !== job) return;
        job.result = result || { variables: [] };
        job.progress = 1;
        this.render();
      });
      return job.result;
    }
    liveInput(data, rows) {
      const variables = {};
      for (const c of this.liveColumns(data)) variables[c] = data.column(c);
      return { target: data.column(this.state.target), control: data.column(this.options.control), weight: data.weight(), variables, cells: data.ids(), rows };
    }
    measures() {
      const out = [['r', F.t('cor.title')]];
      if (this.options.control) out.push(['partial', F.t('cor.partial', { name: this.label(this.options.control) })]);
      const stored = this.stored(F.compare.main());
      if (stored || this.canLive()) out.unshift(['gain', F.t('cor.gain')], ['influence', F.t('cor.effect')]);
      if (stored && stored.variables.some((v) => v.local_influence)) out.unshift(['local', F.t('cor.local', { name: this.label(this.options.control) })]);
      return out;
    }
    template() {
      return '<div class="fm-row">' + this.select('target', F.t('cor.target'), this.targets().map((t) => [t, this.label(t)]), this.state.target) +
        this.select('measure', F.t('common.show'), [], '') + this.compareSelect(F.t('dist.compare'), this.state.compare) +
        '</div><div data-role="summary" style="margin:8px 0"></div><div class="fm-row"><label><input type="search" data-role="query" placeholder="' + F.t('cor.search') + '"></label></div>' +
        '<div data-role="bars"></div>';
    }
    bind() {
      this.bindCompare();
      this.onChange(['target', 'measure', 'compare'], (role, value) => { this.state[role] = value; this.state.selected = null; this.render(); });
      this.$('query').addEventListener('input', (e) => { this.state.query = e.target.value.trim().toLowerCase(); this.render(); });
      this.$('bars').addEventListener('click', (e) => {
        const row = !e.target.closest('[data-info]') && e.target.closest('[data-cor]');
        if (row) this.onSelect(row.dataset.cor);
      });
    }
    subscribe() {
      F.on('params', () => { this.version++; });
      F.on('compare', () => {
        if (!this.element) return;
        this.fill('compare', F.compare.options(), this.state.compare);
        if (this.visible()) this.render();
      });
      F.on('tab', (name) => { if (name !== this.name) F.localmap.clear(); });
    }
    /** A row was clicked: with the effect by place, its points go on the map. */
    onSelect(name) {
      this.state.selected = this.state.selected === name ? null : name;
      this.render();
      F.emit('correlation', { name: this.state.selected });
    }
    /** `{name, value, variable}` for the measure on show, biggest first. */
    rows(data) {
      const measure = this.state.measure;
      let out;
      if (HELD.includes(measure)) {
        const result = this.result(data);
        out = ((result && result.variables) || []).map((v) => ({ name: v.name, variable: v,
          value: measure === 'gain' ? v.gain : measure === 'local' && v.local_influence ? v.local_influence[1] : v.influence }));
      } else out = this.plain(data);
      return out.filter((v) => F.util.ok(v.value)).sort((a, b) => Math.abs(b.value) - Math.abs(a.value));
    }
    /** Correlations of the sample itself. */
    plain(data) {
      const target = data.column(this.state.target), w = this.options.weight ? data.column(this.options.weight) : data.weight();
      const control = this.state.measure === 'partial' ? data.column(this.options.control) : null, at = data.rows();
      return this.options.columns.filter((c) => c !== this.state.target && !(control && c === this.options.control)).map((name) => {
        const col = data.column(name);
        const r = col && target && (control ? F.math.partial(target, col, control, w, at) : F.math.corr(target, col, w, at));
        return { name, value: r ? r.r : null, variable: { name } };
      });
    }
    /** The end of the scale of the bars. */
    scaleEnd(rows) {
      if (this.state.measure === 'r' || this.state.measure === 'partial') return 1;
      const use = rows.filter((v) => !this.isCount(v.name));
      const reach = (v) => (this.state.measure === 'local' && v.variable.local_influence ? Math.abs(v.variable.local_influence[1]) : Math.abs(v.value));
      const max = Math.max(...(use.length ? use : rows).map(reach), 1e-9);
      return this.state.measure === 'gain' ? max : Math.min(1.5, max);
    }
    header(datasets) {
      const pct = (v) => (100 * v).toFixed(0) + '%';
      const lines = datasets.map((d, i) => {
        const r = HELD.includes(this.state.measure) && this.result(d);
        if (!r || r.r2_density == null) return '';
        const name = this.options.control ? this.label(this.options.control).toLowerCase() : '';
        const text = F.t('cor.r2', { alone: '<b>' + pct(r.r2_density) + '</b>', top: '<b>' + pct(r.r2_top) + '</b>', name: F.util.esc(name) });
        return datasets.length === 1 ? text : '<div style="display:flex;justify-content:space-between;gap:10px">' + __swatch(i, F.util.esc(d.label)) + '<span>' + text + '</span></div>';
      });
      return lines.join('') + '<span data-role="progress" style="color:#666;font-weight:400"></span>';
    }
    showProgress() {
      const node = this.element && this.$('progress'), jobs = Object.values(this.live).filter((j) => j.progress < 1);
      if (node) node.textContent = jobs.length ? ' ' + Math.round(100 * jobs[0].progress) + '%' : '';
    }
    rowHtml(v, other, end) {
      const measure = this.state.measure;
      const back = this.state.selected === v.name ? '#fff3c4' : '';
      const draw = (row, colour) => (HELD.includes(measure) ? F.corbars.effect(row.variable, measure, end, colour, !!other) : F.corbars.signed(row.value, end, colour));
      const bars = other ? draw(v, F.corbars.SIDES[0]) + '<div style="height:3px"></div>' + draw(other, F.corbars.SIDES[1]) : draw(v);
      return '<div data-cor="' + F.util.esc(v.name) + '" data-value="' + v.value + '"' + (other ? ' data-other="' + other.value + '"' : '') +
        ' style="display:flex;gap:8px;align-items:center;margin:4px 0;cursor:pointer;background:' + back + '"><div style="flex:1.3;min-width:0;line-height:1.2;overflow-wrap:anywhere">' +
        F.util.esc(this.label(v.name)) + F.corbars.chip(v.variable) + this.info(v.name) + '</div><div style="flex:2;min-width:0">' + bars + '</div></div>';
    }
    render() {
      if (!F.sample.size() && !Object.keys(this.options.results || {}).length) return;
      const measures = this.measures();
      if (!measures.some((m) => m[0] === this.state.measure)) this.state.measure = measures[0][0];
      this.fill('measure', measures, this.state.measure);
      const datasets = [F.compare.main(), F.compare.get(this.state.compare)].filter(Boolean);
      let rows = this.rows(datasets[0]);
      const others = datasets[1] ? new Map(this.rows(datasets[1]).map((v) => [v.name, v])) : null;
      if (others) rows = rows.filter((v) => others.has(v.name));
      const end = this.scaleEnd(others ? [...rows, ...others.values()] : rows);
      this.$('summary').innerHTML = this.header(datasets);
      this.showProgress();
      this.$('bars').innerHTML = rows.length ? F.corbars.scale(this.state.measure, end, measures.find((m) => m[0] === this.state.measure)[1]) + rows.map((v) => this.rowHtml(v, others && others.get(v.name), end)).join('') : '';
      const query = this.state.query;
      if (query) __corHighlight(this.$('bars'), query, Object.fromEntries(rows.map((v) => [v.name, this.label(v.name)])));
      const chosen = this.state.measure === 'local' && rows.find((v) => v.name === this.state.selected);
      if (chosen) F.localmap.show(chosen.variable, this.label(chosen.name)); else F.localmap.clear();
    }
  }
  F.Correlation = F.panels.correlation = Correlation;
})(typeof window !== 'undefined' ? window : globalThis);
