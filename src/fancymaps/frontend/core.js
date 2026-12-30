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
  /** Short text of a number, at most 3 significant figures: 1.2M, 34k, 123, 12.5, 0.42; a dash when missing. */
  util.num = (v) => root.__short(v);
  /** A value of a column as text, by its format {labels?, digits?, unit?}; a dash when missing. */
  util.value = (v, f) => {
    if (v == null || v !== v) return '–';
    const named = f && f.labels && f.labels[String(v)];
    if (named) return F.t ? F.t(named) : named;
    if (typeof v === 'number' && f && f.unit === 'm' && f.digits == null && Math.abs(v) >= 1000) return util.num(v / 1000) + ' km';
    const text = typeof v === 'number' ? (f && f.digits != null ? v.toFixed(f.digits) : util.num(v)) : F.t ? F.t(String(v)) : String(v);
    return f && f.unit ? text + (/^[%°]/.test(f.unit) ? '' : ' ') + f.unit : text;
  };
  /** The unit of a set of values in `unit`: metres become km when the largest reaches 1000. */
  util.scaled = (values, unit) => (unit === 'm' && Math.max(...values.map(Math.abs)) >= 1000 ? { unit: 'km', by: 1000 } : { unit, by: 1 });
  /** A column name as text when it has no label. */
  util.label = (name, labels) => (labels && labels[name]) || String(name).replace(/_/g, ' ').replace(/^./, (c) => c.toUpperCase());
  /** ``[[label, number]]`` of a {label: number} cell (MapLibre hands it back as JSON text), else null. */
  util.shares = (v) => {
    if (typeof v === 'string' && v[0] === '{') {
      try { v = JSON.parse(v); } catch (error) { return null; }
    }
    if (!v || typeof v !== 'object' || Array.isArray(v)) return null;
    const pairs = Object.entries(v);
    return pairs.length && pairs.every(([, x]) => x == null || typeof x === 'number') ? pairs : null;
  };
  /** One bar per label of util.shares: percentages when every number lies between 0 and 1, else against the largest. */
  util.bars = (pairs) => {
    const known = pairs.map(([, x]) => x).filter((x) => x != null);
    const part = known.every((x) => x >= 0 && x <= 1), top = part ? 1 : Math.max(0, ...known) || 1;
    const text = (x) => (x == null ? '–' : !part ? util.num(x) : x > 0 && x < 0.01 ? '<1%' : Math.round(100 * x) + '%');
    return '<div class="fm-bars" style="display:grid;grid-template-columns:minmax(40px,auto) minmax(24px,80px) auto;align-items:center;gap:2px 6px">' + pairs.map(([k, x]) =>
      '<span style="overflow-wrap:anywhere">' + util.esc(F.t ? F.t(k) : k) + '</span><span style="height:7px;background:#eef1f4;display:flex"><i style="width:' +
      Math.round(100 * Math.max(0, x || 0) / top) + '%;background:#0072b2"></i></span><b style="white-space:nowrap;text-align:right">' + util.esc(text(x)) + '</b>').join('') + '</div>';
  };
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
