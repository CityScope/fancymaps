/* Extras of a fancymaps.Map: relief shading, symbols along lines and a black and white background. */
(function (root) {
  'use strict';
  const F = root.FancyMaps = root.FancyMaps || {};
  const R = F.relief = F.relief || {};

  /** Adds the shaded relief below the labels of the background. */
  R.hillshade = (map, tiles, off) => {
    map.addSource('fm-hill', { type: 'raster-dem', tiles: [tiles], tileSize: 256, encoding: 'terrarium', maxzoom: 14 });
    const label = map.getStyle().layers.find((l) => l.type === 'symbol');
    map.addLayer({ id: 'fm-hillshade', type: 'hillshade', source: 'fm-hill', layout: { visibility: off ? 'none' : 'visible' },
      paint: { 'hillshade-exaggeration': 0.5, 'hillshade-shadow-color': '#3d434a', 'hillshade-highlight-color': '#ffffff' } }, label && label.id);
  };

  // --- black and white: every colour of the background becomes its lightness ---
  let context = null;
  const grayText = (text) => {
    context = context || document.createElement('canvas').getContext('2d', { willReadFrequently: true });
    context.fillStyle = '#010203';
    context.fillStyle = text;
    if (context.fillStyle === '#010203') return text;   // not a colour
    context.clearRect(0, 0, 1, 1);
    context.fillRect(0, 0, 1, 1);
    const [r, g, b, a] = context.getImageData(0, 0, 1, 1).data, v = Math.round(0.299 * r + 0.587 * g + 0.114 * b);
    return 'rgba(' + v + ',' + v + ',' + v + ',' + (a / 255).toFixed(3) + ')';
  };
  const grayValue = (value) => {
    if (typeof value === 'string') return grayText(value);
    if (Array.isArray(value)) return value.map(grayValue);
    if (value && value.stops) return { ...value, stops: grayValue(value.stops) };
    return value;
  };
  const colours = (paint) => Object.entries(paint || {}).filter(([key]) => /-color$/.test(key));
  /** A style layer with grey colours. */
  R.grayLayer = (layer) => ({ ...layer, paint: { ...layer.paint, ...Object.fromEntries(colours(layer.paint).map(([k, v]) => [k, grayValue(v)])) } });
  /** Greys the layers on the map, before the data layers are added. */
  R.gray = (map) => {
    for (const layer of map.getStyle().layers) {
      for (const [key, value] of colours(layer.paint)) map.setPaintProperty(layer.id, key, grayValue(value));
    }
  };

  // --- symbols along lines: signed distance field icons, so they take the colour of their line ---
  const SIDE = 64, MID = SIDE / 2;
  // shapes in icon pixels; the line runs left to right through the middle, up is its left side
  const SHAPES = {
    arrow: [[14, 14], [52, 32], [14, 50], [24, 32]],
    tick: [[28, 6], [36, 6], [36, 34], [28, 34]],
    triangle: [[12, 34], [32, 8], [52, 34]],
  };
  const inside = (poly, x, y) => poly.reduce((odd, [x1, y1], i) => {
    const [x2, y2] = poly[(i + 1) % poly.length];
    return (y1 > y) !== (y2 > y) && x < x1 + ((y - y1) / (y2 - y1)) * (x2 - x1) ? !odd : odd;
  }, false);
  const distance = (poly, x, y) => Math.min(...poly.map(([x1, y1], i) => {
    const [x2, y2] = poly[(i + 1) % poly.length], dx = x2 - x1, dy = y2 - y1;
    const t = Math.max(0, Math.min(1, ((x - x1) * dx + (y - y1) * dy) / (dx * dx + dy * dy || 1)));
    return Math.hypot(x - x1 - t * dx, y - y1 - t * dy);
  }));
  const icon = (poly) => {
    const data = new Uint8ClampedArray(SIDE * SIDE * 4);
    for (let y = 0; y < SIDE; y++) {
      for (let x = 0; x < SIDE; x++) {
        const d = (inside(poly, x + 0.5, y + 0.5) ? -1 : 1) * distance(poly, x + 0.5, y + 0.5);
        data[4 * (y * SIDE + x) + 3] = Math.round(255 - 255 * (d / 8 + 0.25));
      }
    }
    return { width: SIDE, height: SIDE, data };
  };
  const addIcon = (map, shape) => { if (!map.hasImage('fm-' + shape)) map.addImage('fm-' + shape, icon(SHAPES[shape]), { sdf: true, pixelRatio: 2 }); };
  let watching = false;
  /** Adds the symbol layer of a line layer. */
  R.symbols = (map, id, layer) => {
    const s = layer.symbol, sided = s.shape !== 'arrow';
    addIcon(map, s.shape);
    // a new background drops the images
    if (!watching) map.on('styleimagemissing', (e) => { const shape = e.id.slice(3); if (SHAPES[shape]) addIcon(map, shape); });
    watching = true;
    map.addLayer({ id: id + '-sym', type: 'symbol', source: id, ...(sided ? { filter: ['!=', ['get', '_side'], 'none'] } : {}),
      layout: { 'symbol-placement': 'line', 'symbol-spacing': s.spacing, 'icon-image': 'fm-' + s.shape, 'icon-size': s.size / MID,
        'icon-allow-overlap': true, 'icon-ignore-placement': true, 'icon-pitch-alignment': 'map', 'icon-rotation-alignment': 'map', 'icon-keep-upright': false,
        ...(sided ? { 'icon-rotate': ['case', ['==', ['get', '_side'], 'right'], 180, 0] } : {}) },
      paint: { 'icon-color': ['get', '_color'], 'icon-opacity': layer.paint['line-opacity'] } });
  };
})(window);
