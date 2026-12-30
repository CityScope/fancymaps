/* Layers below the ground (points, lines and surfaces with depth), drawn with deck.gl over the map.
 * The deck.gl canvas lies over the ground, so drawing what is below with opacity t shows it as through a ground of transparency t. */
(function (root) {
  'use strict';
  const F = root.FancyMaps = root.FancyMaps || {};
  const B = F.below = F.below || {};
  B.state = { ground: 0.6, depth: 1, version: 0 };
  let map = null, overlay = null;

  const rgb = (hex) => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16));
  const colour = (f, alpha, deep) => [...rgb(f.properties._color), Math.round(255 * alpha * (deep ? B.state.ground : 1))];
  const three = () => !!(F.view3d && F.view3d.on);
  /** Height of the ground, metres above the sea, when the terrain is raised. */
  const ground = (lon, lat) => {
    if (!map.getTerrain || !map.getTerrain()) return 0;
    const z = map.queryTerrainElevation([lon, lat]);
    return z == null ? 0 : z + ((map.transform && map.transform.elevation) || 0);
  };
  const raised = () => three() && !!(map.getTerrain && map.getTerrain());
  /** Height of a vertex [lon, lat, depth]: its depth below the ground, or below sea level. */
  const height = (p, sea) => (sea ? 0 : ground(p[0], p[1])) - (p[2] || 0) * B.state.depth;
  /** A vertex as deck.gl reads it. */
  const place = (p, sea) => (three() ? [p[0], p[1], height(p, sea)] : [p[0], p[1], 0]);
  const below = (p, sea) => three() && (sea ? height(p, true) < ground(p[0], p[1]) - 0.5 : (p[2] || 0) > 0.5);
  /** Metres between the vertices added on the relief: about 8 pixels. */
  const spacing = (lat) => Math.max(10, (8 * 78271.517 * Math.cos((lat * Math.PI) / 180)) / 2 ** map.getZoom());
  /** More vertices on long segments, so that lines and edges follow the relief. */
  const follow = (path) => {
    if (!raised() || path.length < 2) return path;
    const step = spacing(path[0][1]);
    const out = [];
    for (let i = 0; i + 1 < path.length; i++) {
      const a = path[i], b = path[i + 1], metres = Math.hypot((b[0] - a[0]) * Math.cos((a[1] * Math.PI) / 180), b[1] - a[1]) * 111320;
      const n = Math.min(200, Math.max(1, Math.ceil(metres / step)));
      for (let k = 0; k < n; k++) out.push([0, 1, 2].map((j) => (a[j] || 0) + (((b[j] || 0) - (a[j] || 0)) * k) / n));
    }
    out.push(path[path.length - 1]);
    return out;
  };
  /** Thin lines from the ground surface to the points. */
  const drops = (id, data, sea) => new deck.PathLayer({ id: id + '-drop', data, billboard: true, widthUnits: 'pixels', getWidth: 1, parameters: { depthTest: true },
    updateTriggers: { getPath: B.state.version, getColor: B.state.version }, getColor: [90, 90, 90, Math.round(200 * B.state.ground)],
    getPath: (d) => [[d.c[0], d.c[1], ground(d.c[0], d.c[1])], place(d.c, sea)] });

  // --- surfaces that fade with depth: _fade = [depth where it starts, depth where nothing is left] ---
  /** The part of a ring where coordinate j (2 is the depth) lies between low and high. */
  const clip = (ring, low, high, j = 2) => [[low, 1], [high, -1]].reduce((points, [level, sign]) => points.flatMap((a, i) => {
    const b = points[(i + 1) % points.length], da = sign * (a[j] - level), db = sign * (b[j] - level), kept = da >= 0 ? [a] : [];
    if (da * db < 0) kept.push(a.map((v, k) => v + ((b[k] - v) * da) / (da - db)));
    return kept;
  }), ring);
  const BANDS = 12;
  /** The fill pieces of a surface: whole, or above the fade and in weaker and weaker bands below it. */
  const pieces = (item) => {
    const fade = item.feature.properties._fade;
    if (!fade) return [{ ...item, alpha: 1 }];
    const [start, end] = fade, step = (end - start) / BANDS;
    const cuts = [{ low: -1e9, high: start, alpha: 1 }, ...Array.from({ length: BANDS }, (_, k) => ({ low: start + k * step, high: start + (k + 1) * step, alpha: 1 - (k + 0.5) / BANDS }))];
    return cuts.map((c) => ({ feature: item.feature, alpha: c.alpha, rings: [clip(item.rings[0].slice(0, -1), c.low, c.high)] })).filter((p) => p.rings[0].length > 2);
  };
  /** A surface in narrow slices along its longer side: one flat triangulation would cut through the relief. */
  const slices = (piece) => {
    const ring = piece.rings[0];
    if (!raised() || ring.length < 3) return [piece];
    const east = Math.cos((ring[0][1] * Math.PI) / 180);
    const range = (j) => [Math.min(...ring.map((p) => p[j])), Math.max(...ring.map((p) => p[j]))];
    const x = range(0), y = range(1), j = (x[1] - x[0]) * east > y[1] - y[0] ? 0 : 1, [low, high] = j ? y : x;
    const n = Math.min(200, Math.ceil(((high - low) * 111320 * (j ? 1 : east)) / spacing(ring[0][1]))), d = (high - low) / (n || 1);
    if (n < 2) return [piece];
    return Array.from({ length: n }, (_, k) => ({ ...piece, rings: [clip(ring, low + k * d, low + (k + 1) * d, j)] })).filter((p) => p.rings[0].length > 2)
      .map((p) => ({ ...p, rings: [[...p.rings[0], p.rings[0][0]]] }));
  };
  /** The outline of a surface as paths; a faded one keeps only what is above the fade. */
  const outline = (item) => {
    const fade = item.feature.properties._fade, ring = item.rings[0];
    if (!fade) return [item];
    return ring.slice(1).flatMap((b, i) => {
      const a = ring[i], limit = fade[0] + 0.01;
      if (a[2] > limit && b[2] > limit) return [];
      const cut = (p, q) => (p[2] > limit ? p.map((v, j) => v + ((q[j] - v) * (p[2] - fade[0])) / (p[2] - q[2])) : p);
      return [{ feature: item.feature, c: [cut(a, b), cut(b, a)] }];
    });
  };

  /** One item per part of the geometries. */
  const items = (features, make) => features.flatMap((f) => (/^Multi/.test(f.geometry.type) ? f.geometry.coordinates : [f.geometry.coordinates]).map((part) => make(part, f)));

  const layersOf = (entry) => {
    const spec = entry.spec, id = 'fm-deep:' + spec.id, features = F.page.features(spec.id), opacity = spec.opacity == null ? 0.8 : spec.opacity;
    const sea = spec.from === 'sea', at = (p) => place(p, sea), under = (p) => below(p, sea);
    const common = { pickable: true, parameters: { depthTest: true }, updateTriggers: { getPosition: B.state.version, getPath: B.state.version, getPolygon: B.state.version } };
    const click = (info) => { if (info.object) F.page.clicked(spec.id, info.object.feature.properties, info.coordinate.slice(0, 2)); };
    if (spec.shape === 'point') {
      const data = items(features, (c, feature) => ({ c, feature }));
      const dots = new deck.ScatterplotLayer({ ...common, id, data, billboard: true, radiusUnits: 'pixels', getRadius: (d) => d.feature.properties._radius || spec.radius || 4, stroked: true, lineWidthUnits: 'pixels', getLineWidth: 1,
        getPosition: (d) => at(d.c), getFillColor: (d) => colour(d.feature, opacity, under(d.c)), getLineColor: (d) => [255, 255, 255, under(d.c) ? Math.round(255 * B.state.ground) : 255], onClick: click });
      return spec.dropLines && three() ? [drops(id, data, sea), dots] : [dots];
    }
    const path = (data, width, alpha, suffix, more) => new deck.PathLayer({ ...common, id: id + suffix, data, widthUnits: 'pixels', getWidth: width, capRounded: !spec.dash, jointRounded: true,
      getPath: (d) => follow(d.c).map(at), getColor: (d) => colour(d.feature, alpha, d.c.every(under)), onClick: click, ...more });
    if (spec.shape === 'line') {
      const more = spec.widthUnit === 'm' ? { widthUnits: 'meters', widthMinPixels: 1 } : {};
      if (spec.dash) Object.assign(more, { getDashArray: spec.dash, dashJustified: false, extensions: [new deck.PathStyleExtension({ dash: true })] });
      return [path(items(features, (c, feature) => ({ c, feature })), spec.width || 2, opacity, '', more)];
    }
    const polygons = items(features, (rings, feature) => ({ rings, c: rings[0], feature }));
    const edge = (usual) => path(polygons.flatMap(outline), spec.edgeWidth == null ? usual : spec.edgeWidth, spec.edgeOpacity == null ? 1 : spec.edgeOpacity, '-edge');
    const edges = (usual) => (spec.edgeWidth === 0 ? [] : [edge(usual)]);
    if (!three()) return edges(2.5);
    const fill = new deck.SolidPolygonLayer({ ...common, id, data: polygons.flatMap(pieces).flatMap(slices), _full3d: true, getPolygon: (d) => d.rings.map((ring) => follow(ring).map(at)),
      getFillColor: (d) => colour(d.feature, opacity * d.alpha, true), onClick: click });
    return [fill, ...edges(1.5)];
  };

  /** Draws the visible layers again. */
  B.render = () => {
    if (!overlay) return;
    B.state.version++;
    const layers = F.page.layers().map((n) => ({ spec: F.page.spec(n), on: F.page.isVisible(n) })).filter((e) => e.on && e.spec.type === 'deep').flatMap(layersOf);
    overlay.setProps({ layers });
  };
  /** Changes `ground` (transparency, 0 to 1) or `depth` (exaggeration). */
  B.set = (key, value) => { B.state[key] = value; B.render(); };
  B.init = (target, cfg) => {
    map = target;
    B.state.ground = cfg.ground;
    overlay = new deck.MapboxOverlay({ interleaved: false, layers: [] });
    map.addControl(overlay);
    // the canvas covers the map; in the corner of the controls it would move with the control bar
    const holder = overlay._container;
    if (holder) { map.getContainer().appendChild(holder); holder.style.cssText = 'position:absolute;left:0;top:0;width:100%;height:100%;pointer-events:none'; }
    map.setMaxPitch(85);
    F.on('view3d', () => { B.render(); map.once('idle', B.render); });
    // elevation tiles arrive and change with the view: place everything again when the map comes to rest
    map.on('idle', () => { if (raised()) B.render(); });
    F.on('terrain', () => map.once('idle', B.render));
    B.render();
  };
})(window);
