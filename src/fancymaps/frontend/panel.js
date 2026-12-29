/* The base of every panel: mount(element) builds it, update(state) draws it again; subclasses override template(), render() and the part methods. */
(function (root) {
  'use strict';
  const F = root.FancyMaps = root.FancyMaps || {};

  class Panel {
    /** @param {object} options the payload of the Python panel */
    constructor(options) {
      this.options = options || {};
      this.name = this.options.name || '';
      this.title = this.options.title || this.name;
      this.labels = this.options.labels || {};
      this.state = {};
      this.element = null;
    }
    /** Text of a column: its label (a key or plain data), else its name. */
    label(key) { return this.labels[key] ? F.t(this.labels[key]) : F.util.label(key); }
    /** The fixed html of the panel (selectors and hosts). */
    template() { return ''; }
    /** Wires the events of the template. */
    bind() {}
    /** Draws what depends on the data. */
    render() {}
    /** @param {HTMLElement} host @returns {Panel} */
    mount(host) {
      this.mountIn(host);
      this.subscribe();
      F.on('lang', () => this.relabel());
      return this;
    }
    /** Listens to FancyMaps events (once). */
    subscribe() {}
    /** Builds the panel without listening (a tab is redrawn by its window). */
    mountIn(host) {
      this.element = F.util.el('div', { class: 'fm-panel fm-' + this.name }, this.template());
      host.appendChild(this.element);
      this.bind();
      this.render();
      this.enhance();
      return this;
    }
    /** Lets the page draw its own selects: FancyMaps.enhanceSelect(node), when set. */
    enhance() {
      if (F.enhanceSelect) for (const node of this.element.querySelectorAll('select')) F.enhanceSelect(node);
    }
    /** The info button of a column (option `info`: {column: text}). */
    info(key) {
      const text = (this.options.info || {})[key];
      return text ? ' <button type="button" class="fm-info" data-info="' + F.util.esc(key) + '" title="' + F.util.esc(F.t(text)) + '">i</button>' : '';
    }
    /** The compare selector; with `compareToggle`, a checkbox that enables it. */
    compareSelect(text, value) {
      const html = this.select('compare', text, F.compare.options(), value);
      if (!this.options.compareToggle) return html;
      return '<input type="checkbox" data-role="compareOn"' + (value ? ' checked' : '') + ' style="margin:0">' + (value ? html : html.replace('<select ', '<select disabled '));
    }
    bindCompare() {
      const box = this.$('compareOn');
      if (!box) return;
      box.addEventListener('change', () => {
        const first = F.compare.options().find((o) => o[0]);
        this.state.compare = box.checked && first ? first[0] : '';
        this.relabel();
      });
    }
    /** Rebuilds the texts after a language change. */
    relabel() {
      this.element.innerHTML = this.template();
      this.bind();
      this.render();
      this.enhance();
    }
    /** Merges `state` and draws again (not while hidden). */
    update(state) {
      Object.assign(this.state, state);
      if (this.element && this.visible()) this.render();
      return this;
    }
    /** On a phone only one window is open: tells the others that this one opened. */
    opened() { if (root.innerWidth <= 600) F.emit('window', this); }
    /** Calls `close` when another window opens on a phone. */
    onOtherWindow(close) { F.on('window', (panel) => { if (panel !== this) close(); }); }
    visible() { return !!(this.element && (this.element.offsetParent || this.element.getClientRects().length)); }
    $(role) { return this.element.querySelector('[data-role="' + role + '"]'); }
    /** A labelled select. */
    select(role, text, pairs, selected) {
      return '<label>' + F.util.esc(text) + '<select data-role="' + role + '">' + F.util.options(pairs, selected) + '</select></label>';
    }
    onChange(roles, fn) {
      for (const role of roles) {
        const node = this.$(role);
        if (node) node.addEventListener('change', (e) => fn.call(this, role, e.target.value, e.target));
      }
    }
    fill(role, pairs, selected) {
      const node = this.$(role);
      if (node) node.innerHTML = F.util.options(pairs, selected);
    }
  }
  F.Panel = Panel;
})(typeof window !== 'undefined' ? window : globalThis);
