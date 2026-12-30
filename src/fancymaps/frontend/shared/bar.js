//__PART 0
/* The one control bar of a map, a row at the bottom beside the statistics button (at the top on a phone): zoom, north, then the page's own buttons. Safe to load twice. */
(function (root) {
  'use strict';
  const F = root.FancyMaps = root.FancyMaps || {}, doc = root.document;
  if (F.bar) return;
  const MAP = '.maplibregl-ctrl-top-left .maplibregl-ctrl-group', LEAFLET = '.leaflet-top.leaflet-left .leaflet-bar';
  const CSS = '.maplibregl-ctrl-top-left{display:flex;flex-direction:row;align-items:flex-start;z-index:1001}' +
    MAP + '{display:flex;flex-direction:row}' + MAP + ' button+button{border-top:0;border-left:1px solid #ddd}' +
    LEAFLET + '{display:flex}' + LEAFLET + '>*{border-bottom:0!important}' + LEAFLET + '>*+*{border-left:1px solid #ccc!important}' +
    MAP + ' .fm-bar-btn,' + LEAFLET + ' .fm-bar-btn{display:flex;align-items:center;justify-content:center;box-sizing:border-box;padding:0;cursor:pointer;color:#222;font:600 12px sans-serif}' +
    LEAFLET + ' .fm-bar-btn{width:30px;height:30px;border:0;background:#fff}' + MAP + ' .fm-bar-btn.on,' + LEAFLET + ' .fm-bar-btn.on{background:#3a6ea8;color:#fff}' +
    '.fm-bar{position:absolute;top:16px;left:16px}.fm-bar>div{background:#fff;border-radius:4px;box-shadow:0 0 0 2px rgba(0,0,0,.1);overflow:hidden}.fm-bar .fm-bar-btn{width:29px;height:29px;border:0;background:#fff}' +
    '.fm-emoji{font-size:16px;line-height:1}' +
    ['.maplibregl-ctrl-top-left', '.leaflet-top.leaflet-left'].map((c) => 'html:not(.fm-phone):not(.ptlos-mobile) ' + c +
      '{top:auto;bottom:22px;left:20px}html:not(.fm-phone):not(.ptlos-mobile):has(.fm-stats-window) ' + c + '{left:68px}').join('') +
    'html:not(.fm-phone):not(.ptlos-mobile) :is(.maplibregl-ctrl-top-left,.leaflet-top.leaflet-left)>*{margin:0}';
  const style = () => {
    if (doc.getElementById('fm-bar-style')) return;
    const node = doc.createElement('style');
    node.id = 'fm-bar-style';
    node.textContent = CSS;
    doc.head.appendChild(node);
  };
  /** The bar; a page without map controls gets its own. */
  const find = () => {
    const there = doc.querySelector(MAP) || doc.querySelector(LEAFLET);
    if (there) return there;
    const corner = doc.createElement('div');
    corner.className = 'maplibregl-ctrl-top-left fm-bar';
    corner.innerHTML = '<div class="maplibregl-ctrl-group"></div>';
    doc.body.appendChild(corner);
    return corner.firstChild;
  };
  /**
   * Adds a button at the end of the bar (once per role).
   * @param {object} o role, title, text or emoji, and click(event)
   * @returns {HTMLElement} the button
   */
  const add = (o) => {
    style();
    const old = doc.querySelector('[data-role="' + o.role + '"]');
    if (old) return old;
    const button = doc.createElement('button');
    button.type = 'button';
    button.className = 'fm-bar-btn';
    button.dataset.role = o.role;
    button.title = o.title;
    const inner = doc.createElement('span');
    inner.className = o.emoji ? 'fm-emoji' : '';
    inner.textContent = o.emoji || o.text;
    button.appendChild(inner);
    button.addEventListener('click', (e) => { e.stopPropagation(); o.click(e); });
    find().appendChild(button);
    return button;
  };
  F.bar = { add, style };
})(window);
