/* FancyMaps namespace: events, panel registry and small helpers. Loaded first; safe to load twice or after other modules. */
(function (root) {
  'use strict';
  const F = root.FancyMaps = root.FancyMaps || {};
  const listeners = F._listeners = F._listeners || {};

  /** Calls fn(data) on every `event` ('move', 'select', 'params', 'level', 'colorby', 'goto', 'sample'). Returns the function that stops it. */
  F.on = F.on || function (event, fn) {
    (listeners[event] = listeners[event] || []).push(fn);
    return () => { listeners[event] = listeners[event].filter((f) => f !== fn); };
  };
  /** Tells every listener of `event`; one that fails does not stop the others. */
  F.emit = F.emit || function (event, data) {
    for (const fn of (listeners[event] || []).slice()) {
      try { fn(data); } catch (e) { console.error(e); }
    }
  };
  F.panels = F.panels || {};

  const util = F.util = F.util || {};
  util.esc = (t) => String(t == null ? '' : t).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  util.ok = (v) => v != null && isFinite(v);
  /** Short text of a number: 1.2M, 34k, 123, 12.5, 0.42; a dash when missing. */
  util.num = (v) => {
    if (!util.ok(v)) return '–';
    const a = Math.abs(v);
    if (a >= 1e9) return (v / 1e9).toFixed(2) + 'G';
    if (a >= 1e6) return (v / 1e6).toFixed(2) + 'M';
    if (a >= 1e4) return (v / 1e3).toFixed(0) + 'k';
    if (a >= 100) return v.toFixed(0);
    if (a >= 10) return v.toFixed(1);
    return a >= 1 || a === 0 ? v.toFixed(1) : v.toFixed(2);
  };
  util.int = (v) => (util.ok(v) ? Math.round(v).toLocaleString('en-US') : '–');
  /** A column name as text when it has no label. */
  util.label = (name, labels) => (labels && labels[name]) || String(name).replace(/_/g, ' ').replace(/^./, (c) => c.toUpperCase());
  /** An element from a tag, attributes and inner html. */
  util.el = (tag, attrs, html) => {
    const node = document.createElement(tag);
    for (const k in attrs || {}) node.setAttribute(k, attrs[k]);
    if (html != null) node.innerHTML = html;
    return node;
  };
  /** <option>s of [value, label] pairs with `selected` chosen. */
  util.options = (pairs, selected) => pairs.map(([v, t]) => '<option value="' + util.esc(v) + '"' + (v === selected ? ' selected' : '') + '>' + util.esc(t) + '</option>').join('');

  /**
   * Draws the panels of a page: each entry is a payload of fancymaps.panels (`name` picks the class in FancyMaps.panels).
   * @param {{panels: object[], map?: object, element?: HTMLElement}} cfg
   * @returns {object} name -> panel
   */
  F.boot = function (cfg) {
    const host = cfg.element || (cfg.map && cfg.map.getContainer && cfg.map.getContainer()) || document.body;
    const made = {};
    if (cfg.map) F.mainMap = cfg.map;
    for (const payload of cfg.panels || []) {
      const Cls = F.panels[payload.name];
      if (!Cls) { console.warn('no panel ' + payload.name); continue; }
      made[payload.name] = new Cls(payload).mount(host);
    }
    if (F.i18n) F.i18n.init(cfg.i18n);
    return made;
  };
})(typeof window !== 'undefined' ? window : globalThis);
