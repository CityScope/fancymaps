//__PART 0
/* The credits of the map data: shown for a few seconds at the start, then behind an (i) beside the choice of the background map. A map without that choice keeps the credits of its library. Safe to load twice. */
(function (root) {
  'use strict';
  const F = root.FancyMaps = root.FancyMaps || {}, doc = root.document, SECONDS = 5;
  if (F.credits) return;
  const OWN = '.maplibregl-ctrl-attrib-inner,.leaflet-control-attribution', CHOICE = '#basemapSelect,#backgroundSelect,.fm-controls-box select[data-role=basemap]';
  const CSS = 'html.fm-credits-in .maplibregl-ctrl-attrib,html.fm-credits-in .leaflet-control-attribution{display:none!important}' +
    '.fm-bg-row{display:flex;align-items:center;gap:6px}.fm-bg-row>:first-child{flex:1 1 auto;min-width:0}' +
    '.fm-credits-i{flex:none;width:20px;height:20px;padding:0;border:1px solid currentColor;border-radius:50%;background:transparent;color:inherit;font:italic 600 12px/1 Georgia,serif;opacity:.75;cursor:pointer}' +
    '.fm-credits-i[aria-expanded=true]{opacity:1;background:#3a6ea8;border-color:#3a6ea8;color:#fff}.fm-credits-text{font:11px/1.4 sans-serif;margin:4px 0 2px;color:inherit}.fm-credits-text a,.fm-credits-start a{color:inherit}' +
    '.fm-credits-start{position:fixed;left:50%;transform:translateX(-50%);bottom:66px;z-index:900;max-width:80vw;padding:2px 8px;border-radius:4px;background:rgba(255,255,255,.88);color:#333;font:11px/1.4 sans-serif}' +
    'html.fm-phone .fm-credits-start,html.ptlos-mobile .fm-credits-start{bottom:calc(116px + env(safe-area-inset-bottom))}html.fm-phone .fm-credits-i,html.ptlos-mobile .fm-credits-i{width:32px;height:32px;font-size:16px}';
  /** The credits as the map library writes them, those of every source on show. */
  const html = () => { const own = doc.querySelector(OWN); return own ? own.innerHTML : ''; };
  let shown = false;
  /** The credits in the open, once per page. */
  const start = () => {
    if (shown || !html()) return;
    const box = doc.createElement('div');
    box.className = 'fm-credits-start';
    box.innerHTML = html();
    for (const extra of box.querySelectorAll('.map-author-info')) extra.remove();
    if (!box.textContent.trim()) return;
    shown = true;
    doc.body.appendChild(box);
    setTimeout(() => box.remove(), SECONDS * 1000);
  };
  /** Puts the (i) beside the choice of the background map; again when the page has moved or redrawn that choice. */
  const dock = () => {
    const select = doc.querySelector(CHOICE);
    if (!select) return;
    if (!doc.getElementById('fm-credits-style')) {
      const style = doc.createElement('style');
      style.id = 'fm-credits-style';
      style.textContent = CSS;
      doc.head.appendChild(style);
      doc.documentElement.classList.add('fm-credits-in');
    }
    start();
    const now = select.closest('.fm-bg-row');
    if (now) return;
    for (const old of doc.querySelectorAll('.fm-bg-row,.fm-credits-text')) old.remove();
    const field = select.closest('.__csel-wrap') || select, row = doc.createElement('div'), button = doc.createElement('button'), text = doc.createElement('div');
    row.className = 'fm-bg-row';
    row.style.marginTop = field.style.marginTop;
    field.style.marginTop = '';
    button.type = 'button';
    button.className = 'fm-credits-i';
    button.textContent = 'i';
    button.setAttribute('aria-controls', 'fm-credits-text');
    button.setAttribute('aria-expanded', 'false');
    text.className = text.id = 'fm-credits-text';
    text.hidden = true;
    button.addEventListener('click', (e) => {
      e.preventDefault();
      e.stopPropagation();
      text.hidden = !text.hidden;
      text.innerHTML = html();
      button.setAttribute('aria-expanded', String(!text.hidden));
    });
    field.before(row);
    row.append(field, button);
    row.after(text);
  };
  F.credits = { dock };
  let n = 0;
  const watch = setInterval(() => { dock(); if (++n > 120) clearInterval(watch); }, 500);
})(window);
