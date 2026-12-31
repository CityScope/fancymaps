/* Ranking: the units of a level ordered by a column, with search by name or rank, a size filter, bars and "Go to". Only the rows in view are drawn. */
(function (root) {
  'use strict';
  const F = root.FancyMaps = root.FancyMaps || {};
  const ROW = 30;

  class Ranking extends F.Panel {
    constructor(options) {
      super(options);
      const o = this.options;
      this.levels = o.levels || {};
      this.state = { level: o.level || Object.keys(this.levels)[0], by: o.column, up: false, min: null, max: null, highlight: -1,
        weight: ((o.weights || [])[0] || {}).key, method: 'mean', per: o.defaultPer };
      this.list = [];
    }
    /** The columns offered to rank by. */
    columns() { return this.options.columns || []; }
    column() { return this.columns().find((c) => c.key === this.state.by) || this.columns()[0]; }
    label(key) {
      const col = this.columns().find((c) => c.key === key);
      return col && col.label ? F.t(col.label) : super.label(key);
    }
    /** The rows of the level, before filters. A subclass can add columns or keep only an area. */
    rows() { return this.levels[this.state.level] || []; }
    /** The row field of the column: `{weight}` and `{method}` in `column.field` follow the selectors. */
    field() {
      const c = this.column();
      return (c.field || c.key).replace('{weight}', this.state.weight).replace('{method}', this.state.method);
    }
    /** The value ranked; an additive column is divided by the size chosen in "Per". */
    value(row) {
      const v = row[this.field()], per = (this.options.per || []).find((p) => p.key === this.state.per);
      if (v == null || !per || !per.column || !this.column().additive) return v;
      const size = row[per.column] / (per.scale || 1);
      return size > 0 ? v / size : null;
    }
    /** Selectors of weight, aggregate and per, each only when the column uses it. */
    measureControls() {
      const c = this.column(), o = this.options, s = this.state, template = c.field || '', parts = [];
      if (template.includes('{weight}')) parts.push(this.select('weight', F.t('rank.weight'), (o.weights || []).map((w) => [w.key, F.t(w.label || w.key)]), s.weight));
      if (template.includes('{method}')) parts.push(this.select('method', F.t('agg.label'), [['mean', F.t('agg.mean')], ['median', F.t('agg.median')]], s.method));
      if (c.additive && (o.per || []).length) parts.push(this.select('per', F.t('rank.per'), o.per.map((p) => [p.key, F.t(p.label || p.key)]), s.per));
      return parts.length ? '<div class="fm-row">' + parts.join('') + '</div>' : '';
    }
    format(v) {
      const c = this.column();
      if (c.percent === 1) return v.toFixed(1) + '%';
      if (c.percent === 2) return (100 * v).toFixed(1) + '%';
      return c.digits != null ? v.toFixed(c.digits) : F.util.num(v);
    }
    levelLabel(k) { const own = (this.options.levelLabels || {})[k]; return own ? F.t(own) : F.util.label(k); }
    template() {
      const s = this.state;
      return '<div class="fm-row">' + this.select('level', F.t('rank.level'), Object.keys(this.levels).map((k) => [k, this.levelLabel(k)]), s.level) +
        this.select('by', F.t('rank.by'), this.columns().map((c) => [c.key, this.label(c.key)]), s.by) +
        '<button type="button" data-role="dir" title="' + F.t('rank.highest') + '" style="flex:none;width:34px;height:28px;cursor:pointer">↓</button></div>' +
        this.measureControls() + this.controls() +
        '<div style="position:relative;display:flex;gap:4px;margin-bottom:6px"><input data-role="search" type="search" autocomplete="off" placeholder="' + F.t('rank.search') + '">' +
        '<div data-role="suggest" style="display:none;position:absolute;left:0;right:0;top:100%;z-index:5;background:#fff;border:1px solid #bbb;max-height:200px;overflow-y:auto"></div></div>' +
        this.head() + '<div data-role="list" style="position:relative;overflow-y:auto;height:300px;border:1px solid #e3e6ea"><div data-role="spacer" style="position:relative"></div></div>';
    }
    /** Extra selectors of a subclass. */
    controls() {
      if (!this.options.sizeColumn) return '';
      const name = this.label(this.options.sizeColumn);
      return '<div class="fm-row"><label>' + F.util.esc(name) + ' ≥<input type="number" data-role="min" min="0"></label><label>≤<input type="number" data-role="max" min="0"></label></div>';
    }
    /** Headings above the rows. */
    head() {
      return '<div style="display:flex;justify-content:flex-end;gap:6px;font-size:12px;color:#777;padding:0 6px 2px"><span data-role="scale" style="flex:1"></span><span>' + F.t('rank.rank') + '</span></div>';
    }
    bind() {
      this.onChange(['level', 'by', 'weight', 'method', 'per'], (role, value) => {
        this.state[role] = value;
        this.state.highlight = -1;
        if (role === 'level') F.emit('level', value);
        if (role === 'by') this.relabel(); else this.render();
      });
      this.onChange(['min', 'max'], (role, value) => { this.state[role] = value === '' ? null : +value; this.render(); });
      this.$('dir').addEventListener('click', () => { this.state.up = !this.state.up; this.$('list').scrollTop = 0; this.render(); });
      this.$('list').addEventListener('scroll', () => this.draw());
      this.$('spacer').addEventListener('click', (e) => this.click(e));
      const search = this.$('search');
      search.addEventListener('input', () => this.suggest());
      search.addEventListener('keydown', (e) => {
        const first = this.$('suggest').querySelector('[data-i]');
        if (e.key === 'Enter' && first) this.pick(+first.dataset.i);
      });
      this.$('suggest').addEventListener('mousedown', (e) => {
        const node = e.target.closest('[data-i]');
        if (node) { e.preventDefault(); this.pick(+node.dataset.i); }
      });
    }
    /** Ranks (highest is 1, ties share): `rank` among all rows, `shown` among the filtered ones. */
    rank() {
      const all = this.rows().filter((r) => F.util.ok(this.value(r)));
      const byValue = (a, b) => this.value(b) - this.value(a) || String(a.name).localeCompare(String(b.name));
      const size = this.options.sizeColumn, s = this.state;
      const keep = (r) => !size || ((s.min == null || r[size] >= s.min) && (s.max == null || r[size] <= s.max));
      const number = (list) => {
        const out = new Map();
        __rankNumbers(list, (r) => this.format(this.value(r)), (r, n) => out.set(r, n));
        return out;
      };
      all.sort(byValue);
      const shown = all.filter(keep), total = number(all), within = number(shown);
      if (s.up) shown.reverse();
      return shown.map((r) => ({ row: r, rank: total.get(r), shown: within.get(r) }));
    }
    render() {
      if (!this.element) return;
      const dir = this.$('dir');
      dir.textContent = this.state.up ? '↑' : '↓';
      dir.title = F.t(this.state.up ? 'rank.lowest' : 'rank.highest');
      this.list = this.rank();
      this.max = Math.max(...this.list.map((e) => Math.abs(this.value(e.row))), 1e-9);
      this.$('scale').innerHTML = this.list.length ? '<span style="display:flex;justify-content:space-between;border-bottom:1px solid #999"><span>0</span><span>' + this.format(this.max / 2) + '</span><span>' + this.format(this.max) + '</span></span>' : '';
      this.$('spacer').style.height = this.list.length * ROW + 'px';
      this.draw();
    }
    rowHtml(entry, i) {
      const r = entry.row, v = this.value(r), title = r.name + (r.parent ? ', ' + r.parent : '');
      return '<div data-i="' + i + '" data-id="' + F.util.esc(r.id) + '" data-value="' + v + '" title="' + F.util.esc(title) + '" style="position:absolute;left:0;right:0;top:' + i * ROW + 'px;height:' + ROW + 'px;box-sizing:border-box;padding:2px 6px;cursor:pointer;' +
        (i === this.state.highlight ? 'background:#fff3c4' : '') + '"><div style="display:flex;gap:6px;font-size:12px;color:#444;white-space:nowrap"><span style="flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis"><b>' + entry.shown + '.</b> ' +
        F.util.esc(r.name) + (r.parent ? ' <span style="color:#777">' + F.util.esc(r.parent) + '</span>' : '') + '</span><b>' + this.format(v) + '</b><span style="min-width:34px;text-align:right;color:#888">#' + entry.rank + '</span></div>' +
        '<div style="height:8px;background:#eef1f4;border-radius:3px;overflow:hidden"><div style="width:' + (100 * Math.abs(v)) / this.max + '%;height:100%;background:' + (v < 0 ? '#0072b2' : '#3a6ea8') + '"></div></div></div>';
    }
    draw() {
      const list = this.$('list');
      this.$('spacer').innerHTML = __rankRows(list.scrollTop, list.clientHeight || 300, ROW, this.list.length, (i) => this.rowHtml(this.list[i], i));
    }
    /** A tap shows the whole name and, when the row has a place, "Go to". */
    click(e) {
      const spacer = this.$('spacer'), node = e.target.closest('[data-i]');
      const old = spacer.querySelector('[data-role="full"]'), was = old && old.dataset.of;
      if (old) old.remove();
      if (!node || was === node.dataset.i) return;
      const row = this.list[+node.dataset.i].row;
      const box = F.util.el('div', { 'data-role': 'full', 'data-of': node.dataset.i }, F.util.esc(row.name + (row.parent ? ', ' + row.parent : '')));
      box.style.cssText = 'position:absolute;left:4px;z-index:5;max-width:calc(100% - 8px);padding:4px 9px;border-radius:7px;background:#1f2933;color:#fff;font-size:12.5px;top:' + node.offsetTop + 'px';
      if (row.lon != null || row.bbox) {
        const go = F.util.el('button', { type: 'button', 'data-role': 'go' }, F.t('rank.go'));
        go.style.cssText = 'display:block;margin-top:5px;min-height:28px;padding:0 12px;border:0;border-radius:14px;background:#2b6cb0;color:#fff;font:600 12px sans-serif;cursor:pointer';
        go.addEventListener('click', (ev) => { ev.stopPropagation(); box.remove(); this.goTo(row); });
        box.appendChild(go);
      }
      spacer.appendChild(box);
    }
    /** Moves the map to a row and emits 'goto'. */
    goTo(row) {
      const map = F.mainMap;
      if (map && row.bbox) map.fitBounds([[row.bbox[0], row.bbox[1]], [row.bbox[2], row.bbox[3]]], { padding: 30 });
      else if (map && row.lon != null) map.flyTo({ center: [row.lon, row.lat], zoom: row.zoom || 12 });
      F.emit('goto', { level: this.state.level, row });
    }
    /** Positions of the list that match a name, or the row of a rank number; null for no text. */
    search(text) {
      const at = (i) => this.list[i];
      return __rankHits(text, this.list.length, (i) => at(i).row.name + (at(i).row.parent ? ', ' + at(i).row.parent : ''), (i) => at(i).shown, this.state.up);
    }
    suggest() {
      const box = this.$('suggest'), hits = this.search(this.$('search').value);
      if (!hits) { box.style.display = 'none'; return; }
      box.innerHTML = hits.map((i) => '<div data-i="' + i + '" style="padding:3px 6px;cursor:pointer;border-bottom:1px solid #f0f0f0">' + this.list[i].shown + '. ' + F.util.esc(this.list[i].row.name) + '</div>').join('') ||
        '<div style="padding:3px 6px;color:#888">' + F.t('rank.nomatch') + '</div>';
      box.style.display = 'block';
    }
    pick(i) {
      this.state.highlight = i;
      this.$('suggest').style.display = 'none';
      this.$('list').scrollTop = Math.max(0, i * ROW - this.$('list').clientHeight / 2 + ROW / 2);
      this.draw();
    }
    mount(host) {
      super.mount(host);
      if (this.options.url) {
        fetch(this.options.url).then((r) => r.json()).then((d) => {
          this.levels = d.levels || d;
          this.state.level = this.levels[this.state.level] ? this.state.level : Object.keys(this.levels)[0];
          this.fill('level', Object.keys(this.levels).map((k) => [k, this.levelLabel(k)]), this.state.level);
          this.render();
        });
      }
      return this;
    }
  }
  F.Ranking = F.panels.ranking = Ranking;
})(typeof window !== 'undefined' ? window : globalThis);
