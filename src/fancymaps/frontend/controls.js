/* The map controls: basemap, shape, opacity, overlays, colour by and opacity by. Subclasses add rows with sections(). */
(function (root) {
  'use strict';
  const F = root.FancyMaps = root.FancyMaps || {};

  class Controls extends F.Panel {
    constructor(options) {
      super(options);
      const o = this.options;
      const first = (o.shapes || [])[0] || {};
      this.state = { info: {}, shade: o.hillshade !== 'off', basemap: o.basemap, shape: first.on === false ? 'none' : first.key, opacity: o.opacity == null ? 0.7 : o.opacity,
        color: ((o.colorColumns || [])[0] || {}).key || '', opacityBy: '', contrast: 0.5 };
      this.map = null;
    }
    label(key) {
      const col = (this.options.colorColumns || []).find((c) => c.key === key);
      return col && col.label ? F.t(col.label) : F.util.label(key);
    }
    field(role, title, body) {
      return '<div class="fm-field"><label class="fm-title">' + F.util.esc(title) + '</label>' + body + '</div>';
    }
    dropdown(role, title, pairs, selected) {
      return this.field(role, title, '<select data-role="' + role + '">' + F.util.options(pairs, selected) + '</select>');
    }
    slider(role, title, value, max) {
      return this.field(role, title, '<input type="range" data-role="' + role + '" min="0" max="' + (max || 100) + '" value="' + value + '">');
    }
    /** The blocks of the panel, top to bottom; a subclass adds, removes or reorders them. */
    sections() {
      const shown = (name) => !this.options.sections || this.options.sections.includes(name);
      return [shown('view') && this.viewSection && this.viewSection(), shown('background') && this.basemapSection(), shown('shape') && this.shapeSection(),
        shown('overlays') && this.overlaySection(), shown('color') && this.colorSection(), shown('color') && this.groupSection(),
        shown('rasters') && this.rasterSection(), shown('ground') && this.groundSection()].filter(Boolean);
    }
    basemapSection() {
      const list = Object.entries(this.options.basemaps || {});
      return list.length ? this.dropdown('basemap', F.t('controls.background'), list.map(([k, v]) => [k, F.t(v)]), this.state.basemap) : '';
    }
    shapeSection() {
      const shapes = this.options.shapes || [];
      if (!shapes.length) return '';
      return this.dropdown('shape', F.t('controls.shape'), [...shapes.map((s) => [s.key, F.t(s.label)]), ['none', F.t('common.none')]], this.state.shape) +
        shapes.filter((s) => s.info).map((s) => '<div>' + F.util.esc(F.t(s.label)) + ' ' + this.infoButton(s) + '</div>' + this.infoText(s)).join('') +
        (shapes[0].ownSlider ? '' : this.slider('opacity', F.t('controls.opacity'), Math.round(100 * this.state.opacity)));
    }
    infoButton(entry) {
      return '<button type="button" class="fm-info" data-about="' + F.util.esc(entry.key) + '" title="' + F.util.esc(F.t(entry.info)) + '" aria-expanded="' + !!this.state.info[entry.key] + '">i</button>';
    }
    infoText(entry) {
      return this.state.info[entry.key] ? '<div data-abouttext="' + F.util.esc(entry.key) + '" style="max-width:220px;margin:2px 0 6px;white-space:pre-line">' + F.util.esc(F.t(entry.info)) + '</div>' : '';
    }
    overlaySection() {
      return (this.options.overlays || []).map((o) => {
        const check = '<label class="fm-check"><input type="checkbox" data-overlay="' + F.util.esc(o.key) + '"' + (o.on === false ? '' : ' checked') + '>' + F.util.esc(F.t(o.label)) + '</label>';
        return o.info ? '<div style="display:flex;align-items:center;gap:6px">' + check + this.infoButton(o) + '</div>' + this.infoText(o) : check;
      }).join('');
    }
    colorSection() {
      const cols = this.options.colorColumns || [];
      if (!cols.length) return '';
      const pairs = cols.map((c) => [c.key, this.label(c.key)]);
      return this.dropdown('color', F.t('controls.color'), pairs, this.state.color) +
        this.dropdown('opacityBy', F.t('controls.opacityby'), [['', F.t('controls.fixed')], ...pairs], this.state.opacityBy) +
        this.slider('contrast', F.t('controls.contrast'), 100 * this.state.contrast);
    }
    /** "Colour by" of the other layers. */
    groupSection() {
      return (this.options.colorGroups || []).map((g, i) => this.dropdown('group' + i, F.t('controls.color') + ': ' + F.t(g.label),
        g.columns.map((c) => [c, this.groupLabel(g.key, c)]), g.color)).join('');
    }
    groupLabel(layer, column) {
      const spec = F.page && F.page.map ? F.page.scaleSpec(layer, column) : null;
      return spec && spec.label ? F.t(spec.label) : F.util.label(column);
    }
    /** One opacity slider for each raster that asks for it. */
    rasterSection() {
      return (this.options.rasterSliders || []).map((r, i) => this.slider('raster' + i, F.t('controls.opacity') + ': ' + F.t(r.title), Math.round(100 * r.value))).join('');
    }
    /** Relief shading, terrain and depth exaggeration and how much of the ground is seen through. */
    groundSection() {
      const three = this.options.threeD || {}, below = this.options.deep && F.below;
      const shade = this.options.hillshade ? '<label class="fm-check"><input type="checkbox" data-role="hillshade"' + (this.state.shade ? ' checked' : '') + '>' + F.util.esc(F.t('controls.hillshade')) + '</label>' : '';
      return shade + (three.terrain ? this.slider('exaggeration', F.t('controls.exaggeration'), Math.round(10 * (three.exaggeration || 1)), 60) : '') +
        (below ? this.slider('ground', F.t('controls.ground'), Math.round(100 * F.below.state.ground)) +
          this.slider('depth', F.t('controls.depthexaggeration'), Math.round(10 * F.below.state.depth), 100) : '');
    }
    /** Whether this panel's own "Colour by" paints the column of the layer. */
    paintsColumn(layer, column) {
      return (this.options.shapes || []).some((s) => s.layers.includes('fm:' + layer)) && (this.options.colorColumns || []).some((c) => c.key === column);
    }
    /** Keeps the dropdown of another layer in step with a colour set from outside. */
    remember(layer, column) {
      const i = (this.options.colorGroups || []).findIndex((g) => g.key === layer);
      if (i < 0 || !this.options.colorGroups[i].columns.includes(column)) return;
      this.options.colorGroups[i].color = column;
      const node = this.$('group' + i);
      if (node) node.value = column;
    }
    template() {
      return '<button type="button" class="fm-btn" data-role="button" title="' + F.t('controls.title') + '" style="bottom:20px;right:20px">🗺️</button>' +
        '<div class="fm-controls-box" data-role="box" style="display:none">' + this.sections().join('<div class="fm-divider"></div>') + '</div>';
    }
    bind() {
      const box = this.$('box');
      F.phone.sheet(box, () => { box.style.display = 'none'; });
      if (F.credits) F.credits.dock();
      this.$('button').addEventListener('click', () => {
        box.style.display = box.style.display === 'none' ? 'block' : 'none';
        if (box.style.display === 'block') this.opened();
      });
      this.onChange(['basemap'], (role, value) => { this.state.basemap = value; if (F.basemap && F.basemap.set) F.basemap.set(this.map, value); F.emit('basemap', value); });
      this.onChange(['shape', 'color', 'opacityBy'], (role, value) => {
        this.state[role] = value;
        if (role === 'color') this.unfix();
        this.apply();
      });
      for (const node of this.element.querySelectorAll('[data-about]')) {
        node.addEventListener('click', () => { this.state.info[node.dataset.about] = !this.state.info[node.dataset.about]; this.relabel(); });
      }
      (this.options.colorGroups || []).forEach((g, i) => this.onChange(['group' + i], (role, value) => { g.color = value; F.page.setColor(value, g.key); }));
      const sliders = { exaggeration: (v) => F.view3d.exaggerate(this.map, this.options.threeD, v / 10),
        ground: (v) => F.below.set('ground', v / 100), depth: (v) => F.below.set('depth', Math.max(1, v) / 10) };
      for (const [role, set] of Object.entries(sliders)) {
        const node = this.$(role);
        if (node) node.addEventListener('input', () => set(+node.value));
      }
      (this.options.rasterSliders || []).forEach((r, i) => {
        this.$('raster' + i).addEventListener('input', (e) => { r.value = e.target.value / 100; this.map.setPaintProperty('fm:' + r.key, 'raster-opacity', r.value); });
      });
      const shade = this.$('hillshade');
      if (shade) shade.addEventListener('change', () => { this.state.shade = shade.checked; this.map.setLayoutProperty('fm-hillshade', 'visibility', shade.checked ? 'visible' : 'none'); });
      if (this.bindViews) this.bindViews();
      for (const role of ['opacity', 'contrast']) {
        const node = this.$(role);
        if (node) node.addEventListener('input', () => { this.state[role] = node.value / 100; this.apply(); });
      }
      for (const check of this.element.querySelectorAll('[data-overlay]')) {
        check.addEventListener('change', () => {
          const overlay = this.options.overlays.find((o) => o.key === check.dataset.overlay);
          overlay.on = check.checked;
          this.apply();
        });
      }
    }
    visibility(layers, on) {
      const page = F.page && F.page.map ? F.page : null;
      for (const id of layers) {
        if (page && page.has(id)) { if (!/-(3d|sym)$/.test(id)) page.setVisible(id.slice(3), on); } else if (this.map.getLayer(id)) this.map.setLayoutProperty(id, 'visibility', on ? 'visible' : 'none');
      }
    }
    /** The layers of the shape on show. */
    shapeLayers() {
      const shape = (this.options.shapes || []).find((s) => s.key === this.state.shape);
      return shape ? shape.layers : [];
    }
    /** Gives the shape on show back its column colours. */
    unfix() {
      if (F.page && F.page.map) for (const id of this.shapeLayers()) if (F.page.has(id)) F.page.fix(id.slice(3).replace(/-(3d|sym)$/, ''), null);
    }
    /** The colour scale of the chosen column (domain from the sample when the column gives none). */
    scale(key) {
      const spec = (this.options.colorColumns || []).find((c) => c.key === key);
      if (!spec) return null;
      return { ...F.colorby.scale(spec, F.sample.column(key), F.sample.weight()), label: this.label(key) };
    }
    /** Puts the state on the map. */
    apply() {
      const map = this.map || F.mainMap, scale = this.scale(this.state.color);
      if (!map) { if (scale) F.emit('colorby', scale); return; }
      this.map = map;
      for (const s of this.options.shapes || []) this.visibility(s.layers, s.key === this.state.shape);
      for (const o of this.options.overlays || []) this.visibility(o.layers, o.on !== false);
      F.emit('layers');
      const layers = this.shapeLayers();
      const fixed = (id) => F.page && F.page.map && F.page.has(id) && F.page.isFixed(id.slice(3).replace(/-(3d|sym)$/, ''));
      const painted = layers.filter((id) => !fixed(id));
      if (scale) F.colorby.paint(map, painted, scale);
      if (scale && F.page && F.page.map) for (const id of layers) if (!/-(3d|sym)$/.test(id)) F.page.noteColor(id.slice(3), scale.key);
      if (scale && F.page && F.page.map && !painted.length) F.emit('legend', { key: 'color', item: null });
      const by = this.state.opacityBy && this.scale(this.state.opacityBy);
      const prop = { fill: 'fill-opacity', circle: 'circle-opacity', line: 'line-opacity', symbol: 'icon-opacity', 'fill-extrusion': 'fill-extrusion-opacity', raster: 'raster-opacity' };
      const ownSlider = ((this.options.shapes || [])[0] || {}).ownSlider;
      for (const id of layers) {
        const layer = map.getLayer(id);
        if (!layer || !prop[layer.type] || (layer.type === 'raster' && ownSlider)) continue;
        const value = by && by.domain && layer.type !== 'fill-extrusion'
          ? F.colorby.opacity(by.domain, ['get', by.key], this.state.opacity, this.state.contrast) : this.state.opacity;
        map.setPaintProperty(id, prop[layer.type], value);
      }
    }
    relabel() {
      const display = this.$('box').style.display;
      super.relabel();
      this.$('box').style.display = display;
      this.apply();
    }
    /** Takes a layer shown or hidden from outside the panel. */
    follow(layer, visible) {
      const id = 'fm:' + layer;
      for (const s of this.options.shapes || []) {
        if (!s.layers.includes(id)) continue;
        if (visible) this.state.shape = s.key; else if (this.state.shape === s.key) this.state.shape = 'none';
        if (this.$('shape')) this.$('shape').value = this.state.shape;
      }
      for (const o of this.options.overlays || []) {
        if (!o.layers.includes(id)) continue;
        o.on = visible;
        const check = this.element.querySelector('[data-overlay="' + CSS.escape(o.key) + '"]');
        if (check) check.checked = visible;
      }
    }
    subscribe() {
      F.on('page:visibility', (e) => this.follow(e.layer, e.visible));
      F.on('params', () => this.apply());
      let light = this.state.basemap;
      F.on('basemap', (key) => { if (key !== 'dark') light = key; });
      F.dark.watch((on) => {
        this.state.basemap = on ? 'dark' : light;
        if (this.$('basemap')) this.$('basemap').value = this.state.basemap;
      });
      this.onOtherWindow(() => { this.$('box').style.display = 'none'; });
    }
    mount(host) {
      super.mount(host);
      this.map = F.mainMap || null;
      const page = F.page && F.page.map ? F.page : null;
      const start = () => {
        for (const g of (page && this.options.colorGroups) || []) page.paint(g.key, g.color);
        this.apply();
        if (this.startViews) this.startViews();
        if (this.options.open && !F.phone.is()) {
          this.$('box').style.display = 'block';
          this.opened();
        }
      };
      if (!page && this.map && this.map.isStyleLoaded && !this.map.isStyleLoaded()) this.map.once('load', start);
      else setTimeout(start, 0);
      if (this.options.threeD && F.view3d && this.map) F.view3d.mount(this.map, this.options.threeD);
      return this;
    }
  }
  F.Controls = F.panels.controls = Controls;
})(typeof window !== 'undefined' ? window : globalThis);
