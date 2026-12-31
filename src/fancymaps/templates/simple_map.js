/* The page of fancymaps.Map: basemap, GeoJSON layers, popups, panels. */
(function () {
  'use strict';
  const F = window.FancyMaps = window.FancyMaps || {};
  const cfg = window.__fancymap;
  const map = new maplibregl.Map({ container: 'map', style: cfg.style.url || cfg.style, center: cfg.center, zoom: cfg.zoom, pitch: cfg.pitch || 0,
    attributionControl: F.phone.is() ? { compact: true } : {} });
  map.addControl(new maplibregl.NavigationControl(), 'top-left');
  F.bar.style();
  if (cfg.texts) F.i18n.add(cfg.texts);
  if (cfg.bounds) map.fitBounds(cfg.bounds, { padding: 30, duration: 0 });
  window.__map = map;
  F.basemap = F.basemap || {};
  F.basemap.set = (m, key) => {
    const spec = cfg.basemaps[key] || key;
    if (!spec) return;
    const gray = !!spec.gray;
    m.setStyle(spec.url || spec, { transformStyle: (old, next) => {
      const mine = old.layers.filter((l) => l.id.startsWith('fm') || l.source === 'fm-terrain');
      const sources = Object.fromEntries(Object.entries(old.sources).filter(([k]) => k.startsWith('fm')));
      const base = gray ? next.layers.map((l) => F.relief.grayLayer(l)) : next.layers;
      return { ...next, terrain: old.terrain, sources: { ...next.sources, ...sources }, layers: [...base, ...mine] };
    } });
  };
  let light = cfg.basemapKey || cfg.style;
  F.on('basemap', (key) => { if (key !== 'dark') light = key; });
  F.dark.watch((on) => {
    // not map.isStyleLoaded(): it is false while any tile loads, and 'load' fires only once
    F.page.ready.then(() => F.basemap.set(map, on ? 'dark' : light));
  });
  const add = (layer, data) => {
    const id = 'fm:' + layer.id;
    if (layer.type === 'deep') return;
    if (layer.type === 'raster') {
      map.addSource(id, { type: 'image', url: layer.url, coordinates: layer.coordinates });
      map.addLayer({ id, type: 'raster', source: id, paint: layer.paint });
      return;
    }
    map.addSource(id, { type: 'geojson', data });
    map.addLayer({ id, type: layer.type, source: id, paint: layer.paint });
    if (layer.symbol) F.relief.symbols(map, id, layer);
    if (layer.extrude && cfg.pitch) {
      map.addLayer({ id: id + '-3d', type: 'fill-extrusion', source: id, paint: {
        'fill-extrusion-color': ['get', '_color'], 'fill-extrusion-height': ['get', '_height'] } });
      map.setLayoutProperty(id, 'visibility', 'none');
    }
  };
  map.once('style.load', async () => {
    const data = await Promise.all(cfg.layers.map((l) => (l.data && l.data.packed ? F.decode(l.data) : l.data || null)));
    if (cfg.style.gray) F.relief.gray(map);
    if (cfg.hillshade) F.relief.hillshade(map, cfg.hillshade, cfg.hillshadeOff);
    cfg.layers.forEach((layer, i) => add(layer, data[i]));
    if (cfg.pitch && F.view3d) F.view3d.on = true;
    F.page.init(map, cfg, data);
    for (const l of cfg.layers) if (l.visible === false) F.page.setVisible(l.id, false);
    const arrows = cfg.layers.filter((l) => l.gray != null);
    if (arrows.length) F.dark.watch((on) => { for (const l of arrows) map.setPaintProperty('fm:' + l.id, 'line-color', F.arrowColor(l.gray, on)); });
    if (cfg.ground != null) F.below.init(map, cfg);
    if (cfg.panels.length) F.page.panels = F.boot({ panels: cfg.panels, map });
    F.page.done();
  });
})();
