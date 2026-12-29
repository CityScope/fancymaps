/* The page of fancymaps.Map: basemap, GeoJSON layers, popups, panels. */
(function () {
  'use strict';
  const F = window.FancyMaps = window.FancyMaps || {};
  const cfg = window.__fancymap;
  const map = new maplibregl.Map({ container: 'map', style: cfg.style, center: cfg.center, zoom: cfg.zoom, pitch: cfg.pitch || 0 });
  map.addControl(new maplibregl.NavigationControl(), 'bottom-left');
  if (cfg.bounds) map.fitBounds(cfg.bounds, { padding: 30, duration: 0 });
  window.__map = map;
  F.basemap = F.basemap || {};
  F.basemap.set = (m, key) => {
    const url = cfg.basemaps[key];
    if (!url) return;
    m.setStyle(url, { transformStyle: (old, next) => {
      const mine = old.layers.filter((l) => l.id.startsWith('fm:'));
      const sources = Object.fromEntries(Object.entries(old.sources).filter(([k]) => k.startsWith('fm:')));
      return { ...next, sources: { ...next.sources, ...sources }, layers: [...next.layers, ...mine] };
    } });
  };
  const esc = (t) => String(t).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const card = (layer, p) => '<b>' + esc(layer.id) + '</b><table>' + layer.popup.map((k) => {
    const v = p[k];
    const text = v == null ? '–' : typeof v === 'number' ? v.toLocaleString('en-US', { maximumFractionDigits: 2 }) : v;
    return '<tr><td>' + esc(k.replace(/_/g, ' ')) + '</td><td><b>' + esc(text) + '</b></td></tr>';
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
