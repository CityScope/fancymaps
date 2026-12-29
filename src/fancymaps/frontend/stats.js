/* The statistics window: a round button, tabs, the sample and the parameter sliders of the computed columns. */
(function (root) {
  'use strict';
  const F = root.FancyMaps = root.FancyMaps || {};

  class StatsPanel extends F.Panel {
    constructor(options) {
      super(options);
      this.tabs = [];
      this.chosen = {};
      this.active = options.default || ((options.tabs || [])[0] || {}).name;
      if (options.sample) F.sample.load(options.sample);
      F.compare.places(options.compare);
      F.i18n.add(options.texts || {});
    }
    template() {
      return '<button type="button" class="fm-btn" data-role="button" title="' + F.t('stats.title') + '" style="bottom:12px;left:10px">📊</button>' +
        '<div class="fm-stats-window" data-role="window" style="display:none"><div class="fm-tabs" data-role="tabs"></div>' +
        this.header() + '<div data-role="params"></div><div data-role="bodies"></div></div>';
    }
    /** Above the tabs' content; a subclass adds its own selectors here. */
    header() {
      const own = this.options.scopes, pairs = own ? own.map((s) => [s.key, F.t(s.label)]) : [['all', F.t('scope.all')], ['view', F.t('scope.view')], ['selection', F.t('scope.selection')]];
      const more = (this.options.selectors || []).map((s) => '<label>' + F.util.esc(F.t(s.label)) + '<select data-selector="' + F.util.esc(s.key) + '">' +
        F.util.options(s.options.map((o) => [o.key, F.t(o.label)]), this.chosen[s.key]) + '</select></label>').join('');
      return '<div class="fm-row" data-role="scopeRow"><label>' + F.t('scope.area') + '<select data-role="scope">' + F.util.options(pairs, this.area || F.sample.scope()) + '</select></label>' + more + '</div>';
    }
    /** A named area or another selector changed: a page reacts to 'scope' / 'selector'. */
    bindHeader() {
      this.$('scope').addEventListener('change', (e) => {
        if (!this.options.scopes) { F.sample.setScope(e.target.value); return; }
        this.area = e.target.value;
        F.emit('scope', this.area);
      });
      for (const node of this.element.querySelectorAll('[data-selector]')) {
        node.addEventListener('change', (e) => {
          this.chosen[node.dataset.selector] = e.target.value;
          F.emit('selector', { key: node.dataset.selector, value: e.target.value });
        });
      }
    }
    /** The panels of the tabs; a subclass adds or replaces tabs here. */
    makeTabs() {
      return (this.options.tabs || []).map((p) => new (F.panels[p.name] || F.Panel)(p));
    }
    mount(host) {
      this.element = F.util.el('div', { class: 'fm-panel fm-' + this.name }, this.template());
      host.appendChild(this.element);
      this.tabs = this.makeTabs();
      for (const tab of this.tabs) this.addTab(tab);
      this.bind();
      this.renderParams();
      this.show(this.active);
      if (this.options.css) this.element.appendChild(F.util.el('style', {}, this.options.css));
      this.enhance();
      this.clearControls(host);
      if (this.options.open) this.toggle(true);
      this.subscribe();
      F.on('lang', () => this.relabel());
      return this;
    }
    /** Moves the map's bottom left controls aside only when the button covers them. */
    clearControls(host) {
      const corner = host.querySelector('.maplibregl-ctrl-bottom-left'), button = this.$('button').getBoundingClientRect();
      if (!corner) return;
      for (const node of corner.children) {
        const r = node.getBoundingClientRect();
        if (r.left < button.right && r.right > button.left && r.top < button.bottom && r.bottom > button.top) {
          corner.style.left = Math.ceil(button.right - corner.getBoundingClientRect().left) + 'px';
          return;
        }
      }
    }
    addTab(tab) {
      const button = F.util.el('button', { type: 'button', class: 'fm-tab', 'data-tab': tab.name }, F.util.esc(F.t(tab.title)));
      button.addEventListener('click', () => this.show(tab.name));
      this.$('tabs').appendChild(button);
      const body = F.util.el('div', { 'data-body': tab.name, style: 'display:none' });
      this.$('bodies').appendChild(body);
      tab.mountIn(body);
    }
    bind() {
      this.$('button').addEventListener('click', () => this.toggle());
      this.bindHeader();
    }
    /** Follows the sample. */
    subscribe() {
      this.onOtherWindow(() => this.toggle(false));
      for (const tab of this.tabs) tab.subscribe();
      F.on('sample', (e) => {
        if (e.why === 'register') this.renderParams();
        clearTimeout(this.timer);
        this.timer = setTimeout(() => this.update(), 30);
      });
    }
    relabel() {
      const open = this.$('window').style.display !== 'none';
      this.element.innerHTML = this.template();
      for (const tab of this.tabs) this.addTab(tab);
      this.bind();
      this.renderParams();
      this.toggle(open);
    }
    toggle(open) {
      const node = this.$('window'), show = open == null ? node.style.display === 'none' : open;
      node.style.display = show ? 'block' : 'none';
      if (show) this.opened();
      if (show) this.show(this.active);
    }
    show(name) {
      this.active = name;
      F.emit('tab', name);
      for (const b of this.element.querySelectorAll('.fm-tab')) b.classList.toggle('active', b.dataset.tab === name);
      for (const d of this.element.querySelectorAll('[data-body]')) d.style.display = d.dataset.body === name ? 'block' : 'none';
      this.update();
    }
    update() {
      const tab = this.tabs.find((t) => t.name === this.active);
      if (tab && this.$('window').style.display !== 'none') tab.update({});
      this.$('scopeRow').style.display = this.active === 'ranking' ? 'none' : 'flex';
      return this;
    }
    /** One slider per parameter of every computed column. */
    renderParams() {
      const host = this.$('params');
      host.innerHTML = '';
      for (const col of F.sample.computed()) {
        for (const key in col.params) {
          const p = col.params[key];
          if (p.min == null || p.max == null) continue;
          const row = F.util.el('div', { class: 'fm-row' }, '<label>' + F.util.esc(p.label ? F.t(p.label) : F.util.label(key)) + ' <b>' + p.value + '</b>' +
            '<input type="range" data-param="' + col.name + '.' + key + '" min="' + p.min + '" max="' + p.max + '" step="' + (p.step || 'any') + '" value="' + p.value + '" style="width:100%">' +
            '<span style="display:flex;justify-content:space-between;font-size:10px;color:#666"><span>' + p.min + '</span><span>' + p.max + '</span></span></label>');
          row.querySelector('input').addEventListener('input', (e) => {
            row.querySelector('b').textContent = e.target.value;
            F.sample.setParam(col.name, key, parseFloat(e.target.value));
          });
          host.appendChild(row);
        }
      }
    }
  }
  F.StatsPanel = F.panels.stats = StatsPanel;
})(typeof window !== 'undefined' ? window : globalThis);
