//__PART 0
/* Text and icon size: a slider after the basemap's opacity that scales every label and icon of a MapLibre map, basemap included, but not circles drawn as icons. Safe to load twice.
 * The map answers getLayoutProperty with the size before scaling, so scripts that set or compare sizes are not disturbed. */
(function (root) {
  'use strict';
  const F = root.FancyMaps = root.FancyMaps || {}, doc = root.document, STORE = 'fancymaps_symbol_size', SIZES = { 'text-size': 16, 'icon-size': 1 };
  if (F.symbolSize) return;
  /** A size (number, zoom curve or expression) times `k`; a curve over the zoom stays at the top level. */
  const times = (v, k) => {
    if (k === 1 || v == null) return v; if (typeof v === 'number') return v * k;
    if (Array.isArray(v)) {
      if (/^interpolate/.test(v[0])) return v.map((x, i) => (i > 3 && i % 2 === 0 ? times(x, k) : x));
      if (v[0] === 'step') return v.map((x, i) => (i > 1 && i % 2 === 0 ? times(x, k) : x));
      return ['*', k, v];
    }
    return v.stops ? Object.assign({}, v, { stops: v.stops.map((s) => [s[0], times(s[1], k)]) }, v.default != null ? { default: times(v.default, k) } : {}) : v;
  };
  const attach = (map) => {
    const set = map.setLayoutProperty.bind(map), get = map.getLayoutProperty.bind(map), base = new Map(); let k = 1;
    const mine = (id, p) => { const l = p in SIZES && map.getLayer(id); return l && l.type === 'symbol' && get(id, 'icon-image') !== '__circle_sdf'; };
    map.getLayoutProperty = (id, p, ...o) => { const b = base.get(id + '\n' + p); return b && map.getLayer(id) ? b.v : get(id, p, ...o); };
    map.setLayoutProperty = (id, p, v, ...o) => { if (!mine(id, p)) return set(id, p, v, ...o); if (k === 1) base.delete(id + '\n' + p); else base.set(id + '\n' + p, { v, now: JSON.stringify(times(v == null ? SIZES[p] : v, k)) }); return set(id, p, k === 1 ? v : times(v == null ? SIZES[p] : v, k), ...o); };
    const fresh = () => {   // layers added since, and those of a new basemap
      if (k === 1 && !base.size) return; const S = map.getStyle(); if (!S) return;
      for (const l of S.layers) for (const p in SIZES) { if (l.type !== 'symbol' || !(l.layout || {})[p === 'text-size' ? 'text-field' : 'icon-image']) continue; const b = base.get(l.id + '\n' + p), v = l.layout[p]; if (!b || JSON.stringify(v) !== b.now) map.setLayoutProperty(l.id, p, v); }
    };
    let wait = 0; map.on('styledata', () => { if (k !== 1 && !wait) wait = setTimeout(() => { wait = 0; fresh(); }, 150); });
    return (to) => {
      const old = [...base].map(([q, b]) => [...q.split('\n'), b.v]); if (k === 1) { k = to; fresh(); return; }
      k = to; old.forEach(([id, p, v]) => { if (map.getLayer(id)) map.setLayoutProperty(id, p, v); }); fresh();
    };
  };
  const load = () => { try { return +root.localStorage.getItem(STORE) || 100; } catch (e) { return 100; } }, save = (v) => { try { root.localStorage.setItem(STORE, v); } catch (e) { /* no storage */ } };
  let tries = 0; const start = () => {
    const map = root.__mainMap || root.__map, near = doc.getElementById('basemapOpacitySlider'); if (!map || !map.setLayoutProperty || !near || !map.isStyleLoaded || !map.getStyle()) { if (tries++ < 240) setTimeout(start, 500); return; }
    if (doc.getElementById('symbolSizeSlider')) return;
    const row = doc.createElement('label'), at = near.closest('label') || near, size = attach(map); row.style.cssText = 'display:block;margin-top:6px';
    const name = F.t && root.FM_TEXTS ? F.t('symbols.size') : 'Text and icon size';
    row.innerHTML = '<span>' + name + '</span> <span id="symbolSizeValue"></span><br><input type="range" id="symbolSizeSlider" min="50" max="250" step="10" style="width:100%">'; at.after(row);
    const input = row.querySelector('input'), show = () => { doc.getElementById('symbolSizeValue').textContent = input.value + '%'; }; input.value = load(); show(); if (+input.value !== 100) size(input.value / 100);
    let frame = 0; input.addEventListener('input', () => { show(); save(input.value); if (!frame) frame = requestAnimationFrame(() => { frame = 0; size(input.value / 100); }); });
  };
  F.symbolSize = { times, attach }; if (doc) start();
})(typeof window !== 'undefined' ? window : globalThis);
