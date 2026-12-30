//__PART 0
/* Dark mode: a button in the control bar; panels and basemap turn dark. A page with its own dark mode defines window.__setDark. Safe to load twice. */
(function (root) {
  'use strict';
  const F = root.FancyMaps = root.FancyMaps || {}, doc = root.document, STORE = 'fancymaps_dark';
  if (F.dark) return;
  const at = (list) => list.map((s) => 'html.mapdark ' + s).join(',');
  const PANELS = ['.fm-stats-window', '.fm-controls-box', '.fm-legend-box', '.fm-menu', '.fm-sheet', '.fm-window', '#layer-switcher', '.maplibregl-popup-content', '.leaflet-control-layers', '.leaflet-popup-content-wrapper', '.hierarchy-legends'];
  const ICONS = ['.maplibregl-ctrl-group', '.maplibregl-ctrl-attrib', '.leaflet-bar', '.leaflet-control-attribution', '.leaflet-control-scale'];
  // greys written in the panels' own styles; the colours of the data stay
  const TEXT = '#111 #222 #333 #444 #456 #555 #666 #667 #777 #778 #888 #889 #99a #1f2933'.split(' '), PAPER = '#fff #fafbfc #f9fafb #f6f7f9 #f5f6f8 #f2f5f9 #f4f4f4'.split(' '), TRACK = '#eef1f4 #e8ecf1 #e9edf2 #e8ebef #e3e7ec #eef3fa'.split(' ');
  const inside = (list) => ':is(' + PANELS.join(',') + ') :is(' + list.join(',') + ')';
  const having = (what, list) => at([inside(list.flatMap((c) => what.map((w) => '[style*="' + w + c + '"]')))]);
  const CSS = at(PANELS) + '{background:#1a1d23!important;color:#e6e6e6;color-scheme:dark}' + at(ICONS) + '{filter:invert(.92) hue-rotate(180deg)}' + at(['.fm-emoji']) + '{filter:invert(1) hue-rotate(180deg)}' +
    having(['color:'], TEXT) + '{color:#c6cbd2!important}' + having(['background:'], PAPER) + '{background:#1a1d23!important}' + having(['background:'], TRACK) + '{background:#2d323b!important}' +
    at([inside(['select', 'input[type=search]', 'input[type=number]', 'button:not(.active):not(.maplibregl-popup-close-button)', '.fm-info'])]) + '{background:#262a32;color:#e6e6e6;border-color:#454b56}' +
    at([inside(['.__csel-btn', '.__csel-list', '.__csel-filter'])]) + '{background:#262a32!important;color:#e6e6e6!important;border-color:#454b56}' + at([inside(['.__csel-item.__csel-sel', '.__csel-item:hover'])]) + '{background:#3a4252}' +
    at(['.fm-menu']) + '{border-color:#454b56}' +
    at([inside(['.fm-title', '.fm-check', '.fm-card'])]) + '{color:#c6cbd2}' + at([inside(['.fm-track'])]) + '{background:#2d323b}' + at([inside(['.fm-menu div:hover', '.fm-card-item:hover']), '.fm-menu div:hover']) + '{background:#2d323b}' +
    at([inside(['.fm-divider', '.fm-card-head', 'hr', 'td', 'tr'])]) + '{border-color:#3a3f48!important}' + at([inside(['text', 'svg[style*="fill:#"]'])]) + '{fill:#c6cbd2!important}' + at([inside(['line[stroke="#e5e8eb"]', 'line[stroke="#eee"]'])]) + '{stroke:#3a3f48}' +
    at(['.fm-grip', '.maplibregl-popup-close-button']) + '{background:#1a1d23!important;color:#e6e6e6}' + at(['.fm-grip button']) + '{background:none!important;color:#e6e6e6}' +
    at(['.maplibregl-popup-anchor-top .maplibregl-popup-tip', '.maplibregl-popup-anchor-top-left .maplibregl-popup-tip', '.maplibregl-popup-anchor-top-right .maplibregl-popup-tip']) + '{border-bottom-color:#1a1d23}' +
    at(['.maplibregl-popup-anchor-bottom .maplibregl-popup-tip', '.maplibregl-popup-anchor-bottom-left .maplibregl-popup-tip', '.maplibregl-popup-anchor-bottom-right .maplibregl-popup-tip']) + '{border-top-color:#1a1d23}' +
    at(['.maplibregl-popup-anchor-left .maplibregl-popup-tip']) + '{border-right-color:#1a1d23}' + at(['.maplibregl-popup-anchor-right .maplibregl-popup-tip']) + '{border-left-color:#1a1d23}' + at(['.leaflet-popup-tip']) + '{background:#1a1d23}' +
    'html.mapdark body,html.mapdark #map{background:#0b0e14}html.mapdark .fm-btn{background:#23272e;color:#eee}';
  const follow = [];
  let on = false, button = null;
  const text = (key, plain) => (F.t && F.t(key) !== key ? F.t(key) : plain);
  const paint = () => {
    if (!button) return;
    button.title = on ? text('dark.off', 'Light mode') : text('dark.on', 'Dark mode');
    button.firstChild.textContent = on ? '☀️' : '🌙';
  };
  /** Switches dark mode on or off. */
  const set = (value) => {
    on = !!value;
    doc.documentElement.classList.toggle('mapdark', on);
    paint();
    for (const fn of follow) fn(on);
  };
  /** Calls fn(on) now if dark, and at every change. */
  const watch = (fn) => {
    follow.push(fn);
    if (on) fn(on);
  };
  /** The basemap follows the mode, through the dropdown of a layer switcher when there is one. */
  const basemap = () => {
    const node = doc.getElementById('basemapSelect'), dark = 'openfreemap_dark';
    if (!node && root.__applyBasemap) watch((value) => root.__applyBasemap(value ? dark : '__initial'));
    if (!node || ![...node.options].some((o) => o.value === dark)) return;
    let before = node.value;
    const pick = (value) => { node.value = value; node.dispatchEvent(new Event('change', { bubbles: true })); };
    watch((value) => {
      if (value && node.value !== dark) { before = node.value; pick(dark); } else if (!value && node.value === dark && before !== dark) pick(before);
    });
  };
  /** The page around this one (documentation), when it has a light and a dark theme. */
  const outer = () => {
    try { return root.parent !== root && root.parent.document.body.hasAttribute('data-md-color-scheme') ? root.parent.document.body : null; } catch (e) { return null; }
  };
  const start = () => {
    if (root.__setDark) return;
    const style = doc.createElement('style');
    style.textContent = CSS;
    doc.head.appendChild(style);
    button = F.bar.add({ role: 'dark', title: '', emoji: '🌙', click: () => {
      set(!on);
      try { root.localStorage.setItem(STORE, on ? '1' : '0'); } catch (e) { /* private mode */ }
    } });
    basemap();
    const page = outer(), themed = () => page.getAttribute('data-md-color-scheme') === 'slate';
    let saved = null;
    try { saved = root.localStorage.getItem(STORE); } catch (e) { /* private mode */ }
    if (page) new MutationObserver(() => set(themed())).observe(page, { attributes: true, attributeFilter: ['data-md-color-scheme'] });
    set(page ? themed() : saved === '1');
    if (F.on) F.on('lang', paint);
  };
  F.dark = { is: () => on, set, watch };
  if (doc.readyState === 'loading') doc.addEventListener('DOMContentLoaded', start);
  else setTimeout(start, 0);
})(window);
