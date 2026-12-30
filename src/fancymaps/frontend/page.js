/* The page of a fancymaps.Map as an object: window.fancymap. Other scripts of the page use it to move the view,
 * show and colour layers, select features, listen to events and add their own panels. */
(function (root) {
  'use strict';
  const F = root.FancyMaps = root.FancyMaps || {};
  const layers = new Map(), panels = new Map();
  let done = null, nextPanel = 0;

  const P = F.page = {
    map: null,
    /** Resolves when the layers and panels are on the map. */
    ready: new Promise((resolve) => { done = resolve; }),
    views: [],
  };
  root.fancymap = P;

  const base = (id) => String(id).replace(/^fm:/, '').replace(/-(3d|sym)$/, '');
  const entry = (name) => {
    const found = layers.get(name);
    if (!found) throw new Error('no layer ' + name);
    return found;
  };
  const controls = () => P.panels && P.panels.controls;

  /** Called by the page once the layers are on the map. */
  P.init = (map, cfg, data) => {
    P.map = map;
    P.three = { extrude: cfg.layers.filter((l) => l.extrude).map((l) => 'fm:' + l.id), height: '_height', ...cfg.terrain };
    cfg.layers.forEach((spec, i) => layers.set(spec.id, { spec, data: data[i], on: spec.visible !== false, color: spec.color || null, popup: spec.popup }));
    map.on('moveend', () => F.emit('page:view', P.getView()));
    for (const e of layers.values()) {
      const id = 'fm:' + e.spec.id;
      for (const target of [id, id + '-3d']) {
        map.on('click', target, (event) => {
          if (map.getLayer(target)) P.clicked(e.spec.id, event.features[0].properties, event.lngLat);
        });
      }
    }
  };
  P.done = () => done(P);

  /** A click on a feature: popup and 'click'. */
  P.clicked = (name, properties, lngLat) => {
    const e = entry(name);
    if (P.picking) return;
    F.emit('page:click', { layer: name, properties, lngLat });
    if (e.popup.length || (e.spec.rest || []).length || (root.__popups || {})[name]) P.popup(name, properties, lngLat);
  };
  const format = (e, column) => (e.spec.scales && e.spec.scales[column]) || (e.spec.units && e.spec.units[column] ? { unit: e.spec.units[column] } : null);
  const cell = (e, p, k) => {
    const v = p[k], f = format(e, k);
    if (v == null) return '–';
    if (f) return F.util.value(v, f);
    if (typeof v === 'boolean') return F.t(v ? 'common.yes' : 'common.no');
    return typeof v === 'number' ? __short(v) : v;
  };
  const table = (e, properties, columns) => '<table>' + columns.map((k) => {
    const pairs = F.util.shares(properties[k]);
    const name = F.util.esc(F.t(k.replace(/_/g, ' ')));
    // bars take the whole width, under their name
    if (pairs) return '<tr><td colspan="2">' + name + F.util.bars(pairs) + '</td></tr>';
    return '<tr><td>' + name + '</td><td><b>' + F.util.esc(cell(e, properties, k)) + '</b></td></tr>';
  }).join('') + '</table>';
  /** The columns of the popup, and the others folded when the layer asks for them. */
  const card = (e, name, properties) => {
    const rest = e.spec.rest ? [...new Set([...e.spec.popup, ...e.spec.rest])].filter((k) => !e.popup.includes(k)) : [];
    return '<b>' + F.util.esc(F.t(name)) + '</b>' + table(e, properties, e.popup) + (rest.length ? '<details><summary style="cursor:pointer">' +
      F.util.esc(F.t('popup.allcolumns')) + ' (' + rest.length + ')</summary><div style="max-height:220px;overflow:auto">' + table(e, properties, rest) + '</div></details>' : '');
  };
  const NARROW_PX = 500;
  /** Opens the card of a feature. */
  P.popup = (name, properties, lngLat) => {
    const e = entry(name), own = (root.__popups || {})[name];
    const html = own ? own(properties) : '<div class="fm-pop">' + card(e, name, properties) + '</div>';
    if (P.open) P.open.remove();
    // on a narrow map a card beside its point would leave the screen: put it above and bring the point under its middle
    const box = P.map.getContainer(), narrow = !own && box.clientWidth < NARROW_PX;
    P.open = new maplibregl.Popup(own ? { maxWidth: '640px', className: 'cellPopup' } : { maxWidth: '320px', ...(narrow ? { anchor: 'bottom' } : {}) })
      .setLngLat(lngLat).setHTML(html).addTo(P.map);
    if (narrow) {
      const at = P.map.project(lngLat);
      P.map.panBy([at.x - box.clientWidth / 2, at.y - 0.8 * box.clientHeight], { duration: 250 });
    }
  };
  /** Columns of the popup of a layer; null gives the layer's own. */
  P.popupColumns = (name, columns) => { const e = entry(name); e.popup = columns || e.spec.popup; };

  /** @returns {{center: number[], zoom: number, pitch: number, bearing: number}} */
  P.getView = () => {
    const c = P.map.getCenter();
    return { center: [c.lng, c.lat], zoom: P.map.getZoom(), pitch: P.map.getPitch(), bearing: P.map.getBearing() };
  };
  /** Moves the camera: {center?, zoom?, pitch?, bearing?} or {bounds: [west, south, east, north]}; `animate` glides there. */
  P.setView = (view, animate) => {
    const options = { duration: animate ? 800 : 0 };
    if (view.bounds) {
      const [w, s, e, n] = view.bounds;
      const { pitch = P.map.getPitch(), bearing = P.map.getBearing() } = view;
      P.map.fitBounds([[w, s], [e, n]], { padding: 30, pitch, bearing, ...options });
    } else P.map.easeTo({ ...view, ...options });
  };

  P.layers = () => [...layers.keys()];
  P.has = (id) => layers.has(base(id));
  P.isShown = (id) => entry(base(id)).on;
  P.isVisible = (name) => entry(name).on;
  P.features = (name) => entry(name).data ? entry(name).data.features : [];
  P.spec = (name) => entry(name).spec;
  P.first = () => P.layers()[0];
  /** Shows or hides a layer. */
  P.setVisible = (name, on) => {
    const e = entry(name), id = 'fm:' + name, three = !!(F.view3d && F.view3d.on), solid = P.map.getLayer(id + '-3d');
    e.on = !!on;
    const put = (target, shown) => { if (P.map.getLayer(target)) P.map.setLayoutProperty(target, 'visibility', shown ? 'visible' : 'none'); };
    put(id, e.on && !(three && solid));
    put(id + '-3d', e.on && three);
    put(id + '-sym', e.on);
    if (e.spec.type === 'deep' && F.below) F.below.render();
    F.emit('layers');
    F.emit('page:visibility', { layer: name, visible: e.on });
  };

  /** The colour spec of a column of a layer; made from the values when the map has none. */
  const scaleSpec = (e, column) => {
    const own = e.spec.scales && e.spec.scales[column];
    if (own) return own;
    const values = P.features(e.spec.id).map((f) => f.properties[column]).filter((v) => v != null);
    if (!values.length) throw new Error(e.spec.id + ': ' + column);
    if (values.every((v) => typeof v === 'number')) {
      const sorted = values.slice().sort((a, b) => a - b), at = (q) => sorted[Math.round(q * (sorted.length - 1))];
      return { key: column, domain: [at(0.02), at(0.98)] };
    }
    return { key: column, categories: [...new Set(values.map(String))].sort() };
  };
  P.scaleSpec = (name, column) => scaleSpec(entry(name), column);
  /** Paints a layer by a column. */
  P.paint = (name, column) => {
    P.fix(name, null);
    const e = entry(name), spec = scaleSpec(e, column);
    const scale = F.colorby.scale(spec);
    scale.label = spec.label ? F.t(spec.label) : F.util.label(column);
    scale.layer = name;
    e.color = column;
    if (e.spec.type === 'deep') {
      for (const f of e.data.features) f.properties._color = scale.color(f.properties[column]);
      F.below.render();
      F.emit('colorby', scale);
    } else F.colorby.paint(P.map, ['fm:' + name, 'fm:' + name + '-3d', 'fm:' + name + '-sym'], scale);
    F.emit('page:color', { layer: name, column });
  };
  const PAINT = { fill: 'fill-color', circle: 'circle-color', line: 'line-color', symbol: 'icon-color', 'fill-extrusion': 'fill-extrusion-color' };
  /** Draws a layer in one colour; null gives back the colours it had. */
  P.fix = (name, color) => {
    const e = entry(name), id = 'fm:' + name;
    if (!color && !e.fixed) return;
    if (e.spec.type === 'deep') {
      for (const f of e.data.features) {
        if (!e.fixed) f.properties._own = f.properties._color;
        f.properties._color = color || f.properties._own;
      }
    } else {
      const saved = e.saved || {};
      for (const target of [id, id + '-3d', id + '-sym']) {
        const layer = P.map.getLayer(target), key = layer && PAINT[layer.type];
        if (!key) continue;
        if (color && !(target in saved)) saved[target] = P.map.getPaintProperty(target, key);
        // a 3D copy made while the colour was fixed takes the colours of the flat layer
        P.map.setPaintProperty(target, key, color || (target in saved ? saved[target] : saved[id]));
      }
      e.saved = color ? saved : null;
    }
    e.fixed = color || null;
    if (e.spec.type === 'deep' && F.below) F.below.render();
    const shape = e.spec.type === 'deep' ? e.spec.shape : e.spec.type;
    F.emit('legend', { key: 'fixed:' + name, item: color ? { type: 'layer', title: name, shape, colors: [color], layers: [id, id + '-3d'], own: name, fixed: true } : null });
  };
  P.isFixed = (name) => !!entry(name).fixed;
  /** Colours a layer (default the first) by a column, keeping the controls in step. */
  P.setColor = (column, name) => {
    const target = name || P.first(), c = controls();
    P.fix(target, null);
    if (c && c.paintsColumn(target, column)) {
      c.state.color = column;
      entry(target).color = column;
      c.relabel();
      F.emit('page:color', { layer: target, column });
    } else {
      if (c) c.remember(target, column);
      P.paint(target, column);
    }
  };
  /** Records the colour painted by the controls. */
  P.noteColor = (name, column) => { entry(name).color = column; };
  P.getColor = (name) => entry(name || P.first()).color;

  const SELECT = 'fm-select';
  const mark = (geometry) => {
    const data = { type: 'FeatureCollection', features: geometry ? [{ type: 'Feature', properties: {}, geometry }] : [] };
    if (P.map.getSource(SELECT)) { P.map.getSource(SELECT).setData(data); return; }
    if (!geometry) return;
    P.map.addSource(SELECT, { type: 'geojson', data });
    P.map.addLayer({ id: SELECT, type: 'line', source: SELECT, filter: ['!=', ['geometry-type'], 'Point'], paint: { 'line-color': '#111', 'line-width': 3.5 } });
    P.map.addLayer({ id: SELECT + '-point', type: 'circle', source: SELECT, filter: ['==', ['geometry-type'], 'Point'],
      paint: { 'circle-radius': 9, 'circle-color': 'rgba(0,0,0,0)', 'circle-stroke-color': '#111', 'circle-stroke-width': 3 } });
  };
  const middle = (geometry) => {
    let c = geometry.coordinates, sum = [0, 0], n = 0;
    const walk = (node) => { if (typeof node[0] === 'number') { sum[0] += node[0]; sum[1] += node[1]; n++; } else node.forEach(walk); };
    walk(c);
    return [sum[0] / n, sum[1] / n];
  };
  /**
   * Selects a feature: outline, popup and the 'select' event.
   * @param {string} name layer
   * @param {number|object} match row number, or {column: value}
   * @param {{popup?: boolean, fly?: boolean}} [options]
   * @returns {object|null} the properties
   */
  P.selectFeature = (name, match, options) => {
    const o = { popup: true, fly: false, ...options }, list = P.features(name);
    const found = typeof match === 'number' ? list[match] : list.find((f) => Object.entries(match).every(([k, v]) => f.properties[k] === v));
    if (!found) return null;
    const at = middle(found.geometry);
    mark(entry(name).spec.type === 'deep' ? null : found.geometry);
    if (o.fly) P.map.easeTo({ center: at });
    if (o.popup) P.popup(name, found.properties, at);
    F.emit('page:select', { layer: name, properties: found.properties });
    return found.properties;
  };
  P.clearSelection = () => {
    if (P.map.getSource(SELECT)) mark(null);
    if (P.open) P.open.remove();
  };

  P.setThreeD = (on) => {
    const c = controls();
    F.view3d.set(P.map, (c && c.options.threeD) || P.three, on);
  };
  P.isThreeD = () => !!(F.view3d && F.view3d.on);
  P.showView = (name) => {
    const c = controls(), i = P.views.indexOf(name);
    if (i < 0) throw new Error('no view ' + name);
    c.showView(i);
  };

  /** Calls fn(data) on 'click', 'select', 'view', 'color', 'visibility' or 'namedview'; returns the function that stops it. */
  P.on = (event, fn) => F.on('page:' + event, fn);

  /**
   * Adds a panel of the page's own.
   * @param {{id?: string, title?: string, content?: string|Element, dock?: string, open?: boolean}} o
   * @returns {{id: string, element: Element, body: Element, open: function(), close: function(), remove: function()}}
   */
  P.addPanel = (o) => {
    const id = o.id || 'panel-' + ++nextPanel;
    P.removePanel(id);
    const made = F.window({ dock: 'left', ...o, role: id });
    made.id = id;
    if (o.open !== false) made.open();
    panels.set(id, made);
    return made;
  };
  P.removePanel = (id) => {
    const there = panels.get(id);
    if (there) there.remove();
    panels.delete(id);
  };
})(window);
