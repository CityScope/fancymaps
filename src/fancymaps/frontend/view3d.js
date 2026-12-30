/* The 3D button: tilts the map, raises terrain from elevation tiles and extrudes the given polygon layers to their height. Off: flat map, pitch 0. */
(function (root) {
  'use strict';
  const F = root.FancyMaps = root.FancyMaps || {};
  const V = F.view3d = F.view3d || {};
  V.on = false;

  const terrain = (map, cfg, on) => {
    if (!cfg.terrain) return;
    if (on && !map.getSource('fm-terrain')) map.addSource('fm-terrain', { type: 'raster-dem', tiles: [cfg.terrain], tileSize: 256, encoding: cfg.encoding || 'terrarium', maxzoom: 14 });
    map.setTerrain(on ? { source: 'fm-terrain', exaggeration: cfg.exaggeration == null ? 1 : cfg.exaggeration } : null);
    F.emit('terrain', on);
  };
  const extrude = (map, cfg, on) => {
    for (const id of cfg.extrude || []) {
      const layer = map.getLayer(id);
      if (!layer) continue;
      const copy = id + '-3d', shown = !(F.page && F.page.map && F.page.has(id)) || F.page.isShown(id);
      if (on && !map.getLayer(copy)) {
        const spec = { id: copy, type: 'fill-extrusion', source: layer.source, paint: {
          'fill-extrusion-color': map.getPaintProperty(id, 'fill-color') || '#bbbbbb',
          'fill-extrusion-height': ['to-number', ['get', cfg.height || 'height'], 6], 'fill-extrusion-opacity': 0.9 } };
        if (layer.sourceLayer) spec['source-layer'] = layer.sourceLayer;
        map.addLayer(spec);
      }
      if (map.getLayer(copy)) map.setLayoutProperty(copy, 'visibility', on && shown ? 'visible' : 'none');
      map.setLayoutProperty(id, 'visibility', on || !shown ? 'none' : 'visible');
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
  /** Adds the button to the control bar; with `cfg.on` the map starts in 3D. */
  V.mount = (map, cfg) => {
    const button = F.bar.add({ role: 'view3d', title: F.t('view3d.button'), text: F.t('view3d.button'), click: () => V.set(map, cfg, !V.on) });
    F.on('view3d', (on) => button.classList.toggle('on', on));
    if (!cfg.on) return;
    V.on = true;
    terrain(map, cfg, true);
    extrude(map, cfg, true);
    button.classList.add('on');
    F.emit('view3d', true);
  };
  /** Sets the vertical exaggeration of the terrain. */
  V.exaggerate = (map, cfg, value) => {
    cfg.exaggeration = value;
    if (V.on) terrain(map, cfg, true);
  };
})(typeof window !== 'undefined' ? window : globalThis);
