/* Vertical section: two clicks draw a line; what lies near it is drawn by distance along the line and depth.
 * Depths are below the ground, so the relief is not drawn. */
(function (root) {
  'use strict';
  const F = root.FancyMaps = root.FancyMaps || {};
  const H = 240, L = 46, R = 12, T = 12, B = 30, LINE = 'fm-section';

  const ticks = (lo, hi, n) => {
    const raw = (hi - lo) / n || 1, mag = Math.pow(10, Math.floor(Math.log10(raw))), step = [1, 2, 5, 10].find((k) => k * mag >= raw) * mag, out = [];
    for (let v = Math.ceil(lo / step) * step; v <= hi + step * 1e-6; v += step) out.push(+v.toPrecision(12));
    return out;
  };
  const parts = (geometry) => {
    const c = geometry.coordinates, deep = { Point: 0, MultiPoint: 1, LineString: 1, MultiLineString: 2, Polygon: 2, MultiPolygon: 3 }[geometry.type];
    if (geometry.type === 'Point') return [[c]];
    if (geometry.type === 'MultiPoint') return c.map((p) => [p]);
    return deep === 1 ? [c] : deep === 2 ? c : c.flat();
  };

  /** Metres along the line from `a` to `b` (s) and beside it (o) of a [lon, lat]. */
  F.sectionFrame = (a, b) => {
    const kx = 111320 * Math.cos((a[1] * Math.PI) / 180), ky = 111320;
    const bx = (b[0] - a[0]) * kx, by = (b[1] - a[1]) * ky, length = Math.hypot(bx, by) || 1, ux = bx / length, uy = by / length;
    return { length, at: (p) => { const x = (p[0] - a[0]) * kx, y = (p[1] - a[1]) * ky; return { s: x * ux + y * uy, o: -x * uy + y * ux, z: p[2] || 0 }; } };
  };
  /** Where the edges of a path cross the line: [{s, z}], in order of s. */
  F.sectionCrossings = (frame, path) => {
    const q = path.map(frame.at), out = [];
    for (let i = 0; i + 1 < q.length; i++) {
      const a = q[i], b = q[i + 1];
      if ((a.o < 0) === (b.o < 0)) continue;
      const t = a.o / (a.o - b.o), s = a.s + (b.s - a.s) * t;
      if (s >= 0 && s <= frame.length) out.push({ s, z: a.z + (b.z - a.z) * t });
    }
    return out.sort((x, y) => x.s - y.s);
  };
  /**
   * What the section shows: {buildings: [[s0, s1, height, colour]], surfaces: [[points, colour]], ground: [[s0, s1, colour]],
   * lines: [[points, colour]], points: [[s, depth, colour]]}.
   */
  F.sectionItems = (frame, layers, width) => {
    const out = { buildings: [], surfaces: [], ground: [], lines: [], points: [] };
    const inside = (p) => p.s >= 0 && p.s <= frame.length && Math.abs(p.o) <= width;
    for (const { spec, features } of layers) {
      for (const f of features) {
        const colour = f.properties._color || '#666666', type = f.geometry.type;
        for (const path of parts(f.geometry)) {
          if (/Point$/.test(type)) {
            const p = frame.at(path[0]);
            if (inside(p)) out.points.push([p.s, p.z, colour]);
          } else if (spec.extrude) {
            const q = path.map(frame.at), near = q.filter(inside).map((p) => p.s).concat(F.sectionCrossings(frame, path).map((p) => p.s));
            if (near.length) out.buildings.push([Math.min(...near), Math.max(...near), f.properties._height || 0, colour]);
          } else if (/Polygon$/.test(type)) {
            const cut = F.sectionCrossings(frame, path);
            if (cut.length < 2) continue;
            if (spec.type === 'deep') out.surfaces.push([cut, colour]);
            else for (let i = 0; i + 1 < cut.length; i += 2) out.ground.push([cut[i].s, cut[i + 1].s, colour]);
          } else {
            const q = path.map(frame.at);
            for (let i = 0; i + 1 < q.length; i++) {
              const a = q[i], b = q[i + 1], n = Math.max(1, Math.ceil(Math.hypot(b.s - a.s, b.o - a.o) / Math.max(1, width / 2)));
              const run = [];
              for (let k = 0; k <= n; k++) {
                const p = { s: a.s + (b.s - a.s) * k / n, o: a.o + (b.o - a.o) * k / n, z: a.z + (b.z - a.z) * k / n };
                if (inside(p)) run.push(p);
              }
              if (run.length > 1) out.lines.push([run, colour]);
              else if (run.length) out.points.push([run[0].s, run[0].z, colour]);
            }
          }
        }
      }
    }
    return out;
  };

  class Section extends F.Panel {
    constructor(options) {
      super(options);
      this.state = { width: this.options.width, ends: [], picking: false };
    }
    mount() {
      this.window = F.window({ role: 'section', title: this.options.title, dock: 'bottom', onClose: () => this.clear() });
      this.element = this.window.body;
      this.button = F.bar.add({ role: 'section', title: F.t(this.options.title), emoji: '✂️', click: () => (this.state.picking || this.window.isOpen() ? this.stop() : this.pick()) });
      F.on('lang', () => { this.button.title = F.t(this.options.title); if (this.window.isOpen()) this.render(); });
      F.on('layers', () => { if (this.window.isOpen()) this.render(); });
      F.page.ready.then(() => F.page.map.on('click', (e) => this.click([e.lngLat.lng, e.lngLat.lat])));
      return this;
    }
    pick() {
      this.clear();
      if (F.phone.is()) F.emit('window', this.window);   // the other sheets would cover the map to click
      this.state.picking = true;
      this.button.classList.add('on');
      F.page.picking = true;
      F.page.map.getCanvas().style.cursor = 'crosshair';
    }
    stop() { this.window.close(); this.clear(); }
    clear() {
      this.state.picking = false;
      this.state.ends = [];
      const map = F.page.map;
      if (this.button) this.button.classList.remove('on');
      setTimeout(() => { F.page.picking = false; }, 0);
      if (!map) return;
      map.getCanvas().style.cursor = '';
      this.draw();
    }
    click(point) {
      if (!this.state.picking) return;
      this.state.ends.push(point);
      this.draw();
      if (this.state.ends.length < 2) return;
      this.state.picking = false;
      F.page.map.getCanvas().style.cursor = '';
      setTimeout(() => { F.page.picking = false; }, 0);
      this.window.open();
      this.render();
    }
    /** The line on the map. */
    draw() {
      const map = F.page.map, ends = this.state.ends;
      const data = { type: 'FeatureCollection', features: ends.map((p) => ({ type: 'Feature', properties: {}, geometry: { type: 'Point', coordinates: p } }))
        .concat(ends.length > 1 ? [{ type: 'Feature', properties: {}, geometry: { type: 'LineString', coordinates: ends } }] : []) };
      if (map.getSource(LINE)) { map.getSource(LINE).setData(data); return; }
      if (!ends.length) return;
      map.addSource(LINE, { type: 'geojson', data });
      map.addLayer({ id: LINE, type: 'line', source: LINE, paint: { 'line-color': '#111', 'line-width': 2.5, 'line-dasharray': [3, 2] } });
      map.addLayer({ id: LINE + '-ends', type: 'circle', source: LINE, filter: ['==', ['geometry-type'], 'Point'], paint: { 'circle-radius': 5, 'circle-color': '#fff', 'circle-stroke-color': '#111', 'circle-stroke-width': 2 } });
    }
    /** The layers on show, with their features. */
    layers() {
      return F.page.layers().filter((n) => F.page.isVisible(n)).map((n) => ({ spec: F.page.spec(n), features: F.page.features(n) }));
    }
    render() {
      if (this.state.ends.length < 2) return;
      const W = F.phone.is() ? 360 : 600;   // the drawing is scaled to the window: keep the text readable
      const frame = F.sectionFrame(...this.state.ends), found = F.sectionItems(frame, this.layers(), this.state.width);
      const depths = [0, ...found.points.map((p) => p[1]), ...found.surfaces.flatMap((s) => s[0].map((p) => p.z)), ...found.lines.flatMap((l) => l[0].map((p) => p.z)),
        ...found.buildings.map((b) => -b[2])];
      let top = Math.min(...depths), bottom = Math.max(...depths);
      if (bottom - top < 10) bottom = top + 10;
      const x = (s) => L + (s / frame.length) * (W - L - R), y = (d) => T + ((d - top) / (bottom - top)) * (H - T - B);
      const times = ((H - T - B) / (bottom - top)) / ((W - L - R) / frame.length);
      const deep = F.util.scaled([top, bottom], 'm');
      let body = ticks(top, bottom, 5).map((d) => '<line x1="' + L + '" x2="' + (W - R) + '" y1="' + y(d) + '" y2="' + y(d) + '" stroke="#8884"/><text x="' + (L - 4) + '" y="' + (y(d) + 3) + '" text-anchor="end">' + F.util.num(d / deep.by) + '</text>').join('');
      body += ticks(0, frame.length, W < 500 ? 4 : 6).map((s) => '<text x="' + x(s) + '" y="' + (H - B + 13) + '" text-anchor="middle">' + F.util.num(s) + '</text>').join('');
      body += found.buildings.map(([a, b, h, c]) => '<rect x="' + x(a) + '" y="' + y(-h) + '" width="' + Math.max(1.5, x(b) - x(a)) + '" height="' + (y(0) - y(-h)) + '" fill="' + c + '" fill-opacity=".85"/>').join('');
      body += found.ground.map(([a, b, c]) => '<line x1="' + x(a) + '" x2="' + x(b) + '" y1="' + y(0) + '" y2="' + y(0) + '" stroke="' + c + '" stroke-width="6"/>').join('');
      body += '<line x1="' + L + '" x2="' + (W - R) + '" y1="' + y(0) + '" y2="' + y(0) + '" stroke="currentColor" stroke-width="1.5"/>';
      body += found.surfaces.concat(found.lines).map(([pts, c]) => '<polyline fill="none" stroke="' + c + '" stroke-width="2.5" points="' + pts.map((p) => x(p.s).toFixed(1) + ',' + y(p.z).toFixed(1)).join(' ') + '"/>').join('');
      body += found.points.map(([s, d, c]) => '<circle cx="' + x(s).toFixed(1) + '" cy="' + y(d).toFixed(1) + '" r="3.5" fill="' + c + '" stroke="#fff"/>').join('');
      body += '<text x="' + (L + W - R) / 2 + '" y="' + (H - 3) + '" text-anchor="middle">' + F.util.esc(F.t('section.distance')) + ' (m)</text>';
      body += '<text transform="translate(10,' + (H - B + T) / 2 + ') rotate(-90)" text-anchor="middle">' + F.util.esc(F.t('common.depth')) + ' (' + deep.unit + ')</text>';
      if (times > 1.2 || times < 0.8) body += '<text x="' + (W - R) + '" y="' + (H - 3) + '" text-anchor="end">×' + F.util.num(times) + ' ↕</text>';
      this.element.innerHTML = '<label>' + F.util.esc(F.t('section.width')) + ' <select data-role="width">' +
        F.util.options(this.options.widths.map((w) => [String(w), w + ' m']), String(this.state.width)) + '</select></label>' +
        '<svg viewBox="0 0 ' + W + ' ' + H + '" style="display:block;width:100%;font:11.5px sans-serif;fill:currentColor">' + body + '</svg>';
      this.onChange(['width'], (role, value) => { this.state.width = +value; this.render(); });
    }
  }
  F.Section = F.panels.section = Section;
})(window);
