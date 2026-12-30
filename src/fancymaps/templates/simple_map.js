/* The page of fancymaps.Map: basemap, GeoJSON layers, popups, panels. */
(function () {
  'use strict';
  const F = window.FancyMaps = window.FancyMaps || {};
  const cfg = window.__fancymap;
  const map = new maplibregl.Map({ container: 'map', style: cfg.style, center: cfg.center, zoom: cfg.zoom, pitch: cfg.pitch || 0,
    attributionControl: F.phone.is() ? { compact: true } : {} });
  map.addControl(new maplibregl.NavigationControl(), 'top-left');
  F.bar.style();
  if (cfg.texts) F.i18n.add(cfg.texts);
  if (cfg.bounds) map.fitBounds(cfg.bounds, { padding: 30, duration: 0 });
  window.__map = map;
  F.basemap = F.basemap || {};
  F.basemap.set = (m, key) => {
    const url = cfg.basemaps[key] || key;
    if (!url) return;
    m.setStyle(url, { transformStyle: (old, next) => {
      const mine = old.layers.filter((l) => l.id.startsWith('fm:') || l.source === 'fm-terrain');
      const sources = Object.fromEntries(Object.entries(old.sources).filter(([k]) => k.startsWith('fm')));
      return { ...next, terrain: old.terrain, sources: { ...next.sources, ...sources }, layers: [...next.layers, ...mine] };
    } });
  };
  let light = cfg.style;
  F.on('basemap', (key) => { if (key !== 'dark') light = key; });
  F.dark.watch((on) => {
    const put = () => F.basemap.set(map, on ? 'dark' : light);
    if (map.isStyleLoaded()) put(); else map.once('load', put);
  });
  const esc = (t) => String(t).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const card = (layer, p) => '<b>' + esc(F.t(layer.id)) + '</b><table>' + layer.popup.map((k) => {
    const v = p[k];
    const text = v == null ? '–' : typeof v === 'number' ? __short(v) : v;
    return '<tr><td>' + esc(F.t(k.replace(/_/g, ' '))) + '</td><td><b>' + esc(text) + '</b></td></tr>';
  }).join('') + '</table>';
  map.once('style.load', () => {
    for (const layer of cfg.layers) {
      const id = 'fm:' + layer.id;
      map.addSource(id, { type: 'geojson', data: layer.data });
      map.addLayer({ id, type: layer.type, source: id, paint: layer.paint });
      if (layer.extrude && cfg.pitch) {
        map.addLayer({ id: id + '-3d', type: 'fill-extrusion', source: id, paint: {
          'fill-extrusion-color': ['get', '_color'], 'fill-extrusion-height': ['get', '_height'] } });
        map.setLayoutProperty(id, 'visibility', 'none');
      }
      if (layer.popup.length) {
        const own = (window.__popups || {})[layer.id];
        map.on('click', id, (e) => new maplibregl.Popup(own ? { maxWidth: '640px', className: 'cellPopup' } : {}).setLngLat(e.lngLat)
          .setHTML(own ? own(e.features[0].properties) : card(layer, e.features[0].properties)).addTo(map));
      }
    }
    if (cfg.panels.length) F.boot({ panels: cfg.panels, map });
  });
})();
