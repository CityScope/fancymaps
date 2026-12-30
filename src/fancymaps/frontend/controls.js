/* The map controls: basemap, shape, opacity, overlays, colour by and opacity by. Subclasses add rows with sections(). */
(function (root) {
  'use strict';
  const F = root.FancyMaps = root.FancyMaps || {};

  class Controls extends F.Panel {
    constructor(options) {
      super(options);
      const o = this.options;
      this.state = { basemap: o.basemap, shape: ((o.shapes || [])[0] || {}).key, opacity: o.opacity == null ? 0.7 : o.opacity,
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
      return [this.basemapSection(), this.shapeSection(), this.overlaySection(), this.colorSection()].filter(Boolean);
    }
    basemapSection() {
      const list = Object.entries(this.options.basemaps || {});
      return list.length ? this.dropdown('basemap', F.t('controls.background'), list.map(([k, v]) => [k, F.t(v)]), this.state.basemap) : '';
    }
    shapeSection() {
      const shapes = this.options.shapes || [];
      if (!shapes.length) return '';
      return this.dropdown('shape', F.t('controls.shape'), [...shapes.map((s) => [s.key, F.t(s.label)]), ['none', F.t('common.none')]], this.state.shape) +
        this.slider('opacity', F.t('controls.opacity'), Math.round(100 * this.state.opacity));
    }
    overlaySection() {
      return (this.options.overlays || []).map((o) => '<label class="fm-check"><input type="checkbox" data-overlay="' + F.util.esc(o.key) + '"' + (o.on === false ? '' : ' checked') + '>' + F.util.esc(F.t(o.label)) + '</label>').join('');
    }
    colorSection() {
      const cols = this.options.colorColumns || [];
      if (!cols.length) return '';
      const pairs = cols.map((c) => [c.key, this.label(c.key)]);
      return this.dropdown('color', F.t('controls.color'), pairs, this.state.color) +
        this.dropdown('opacityBy', F.t('controls.opacityby'), [['', F.t('controls.fixed')], ...pairs], this.state.opacityBy) +
        this.slider('contrast', F.t('controls.contrast'), 100 * this.state.contrast);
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
      this.onChange(['shape', 'color', 'opacityBy'], (role, value) => { this.state[role] = value; this.apply(); });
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
      for (const id of layers) if (this.map.getLayer(id)) this.map.setLayoutProperty(id, 'visibility', on ? 'visible' : 'none');
    }
    /** The layers of the shape on show. */
    shapeLayers() {
      const shape = (this.options.shapes || []).find((s) => s.key === this.state.shape);
      return shape ? shape.layers : [];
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
      if (scale) F.colorby.paint(map, layers, scale);
      const by = this.state.opacityBy && this.scale(this.state.opacityBy);
      const prop = { fill: 'fill-opacity', circle: 'circle-opacity', line: 'line-opacity', 'fill-extrusion': 'fill-extrusion-opacity' };
      for (const id of layers) {
        const layer = map.getLayer(id);
        if (!layer || !prop[layer.type]) continue;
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
    subscribe() {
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
      const start = () => this.apply();
      if (this.map && this.map.isStyleLoaded && !this.map.isStyleLoaded()) this.map.once('load', start);
      else setTimeout(start, 0);
      if (this.options.threeD && F.view3d && this.map) F.view3d.mount(this.map, this.options.threeD);
      return this;
    }
  }
  F.Controls = F.panels.controls = Controls;
})(typeof window !== 'undefined' ? window : globalThis);
