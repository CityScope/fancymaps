/* The 3D button: tilts the map, raises terrain from elevation tiles and extrudes the given polygon layers to their height. Off: flat map, pitch 0. */
(function (root) {
  'use strict';
  const F = root.FancyMaps = root.FancyMaps || {};
  const V = F.view3d = F.view3d || {};
  V.on = false;

  const terrain = (map, cfg, on) => {
    if (!cfg.terrain) return;
    if (on && !map.getSource('fm-terrain')) map.addSource('fm-terrain', { type: 'raster-dem', tiles: [cfg.terrain], tileSize: 256, encoding: cfg.encoding || 'terrarium', maxzoom: 14 });
    map.setTerrain(on ? { source: 'fm-terrain', exaggeration: cfg.exaggeration || 1 } : null);
  };
  const extrude = (map, cfg, on) => {
    for (const id of cfg.extrude || []) {
      const layer = map.getLayer(id);
      if (!layer) continue;
      const copy = id + '-3d';
      if (on && !map.getLayer(copy)) {
        const spec = { id: copy, type: 'fill-extrusion', source: layer.source, paint: {
          'fill-extrusion-color': map.getPaintProperty(id, 'fill-color') || '#bbbbbb',
          'fill-extrusion-height': ['to-number', ['get', cfg.height || 'height'], 6], 'fill-extrusion-opacity': 0.9 } };
        if (layer.sourceLayer) spec['source-layer'] = layer.sourceLayer;
        map.addLayer(spec);
      }
      if (map.getLayer(copy)) map.setLayoutProperty(copy, 'visibility', on ? 'visible' : 'none');
      map.setLayoutProperty(id, 'visibility', on ? 'none' : 'visible');
    }
  };
  /** Switches 3D on or off. */
  V.set = (map, cfg, on) => {
    V.on = on;
    terrain(map, cfg, on);
    extrude(map, cfg, on);
    map.easeTo({ pitch: on ? cfg.pitch || 60 : 0, bearing: on ? map.getBearing() : 0, duration: 600 });
    F.emit('view3d', on);
  };
  /** Adds the button at the top left of the map. */
  V.mount = (map, cfg) => {
    const host = map.getContainer();
    if (host.querySelector('[data-role="view3d"]')) return;
    const button = F.util.el('button', { type: 'button', 'data-role': 'view3d', title: F.t('view3d.button'), class: 'fm-btn' }, F.t('view3d.button'));
    button.style.cssText = 'top:10px;left:10px;font:600 13px sans-serif';
    button.addEventListener('click', () => {
      V.set(map, cfg, !V.on);
      button.style.background = V.on ? '#3a6ea8' : '#fff';
      button.style.color = V.on ? '#fff' : '#222';
    });
    host.appendChild(button);
  };
})(typeof window !== 'undefined' ? window : globalThis);
