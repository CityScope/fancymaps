/* Legend: colour ramps with their end values, categories, layer names, circle sizes and opacity; follows 'colorby' when asked. Items with `layers` show while one is on the map. */
(function (root) {
  'use strict';
  const F = root.FancyMaps = root.FancyMaps || {};

  class Legend extends F.Panel {
    constructor(options) {
      super(options);
      this.items = (this.options.items || []).slice();
    }
    /** One item's html by type: 'ramp', 'categories', 'layer', 'circles' or 'opacity'. */
    item(it) {
      const esc = F.util.esc, ticks = (d) => '<div style="display:flex;justify-content:space-between;font-size:8.5px"><span>' + F.util.num(d[0]) + '</span>' +
        (d.length > 2 ? '<span>' + F.util.num(d[1]) + '</span>' : '') + '<span>' + F.util.num(d[d.length - 1]) + '</span></div>';
      let body = '';
      if (it.type === 'categories') {
        const pairs = Array.isArray(it.categories) ? it.categories : Object.entries(it.categories);
        body = pairs.map(([v, c]) => '<div><span style="display:inline-block;width:11px;height:11px;border-radius:3px;margin-right:5px;background:' + c + '"></span>' + esc(v) + '</div>').join('');
      } else if (it.type === 'layer') {
        const c = it.colors, fill = c.length < 2 ? c[0] : 'linear-gradient(to right,' + c.map((x, i) => x + ' ' + i * 100 / c.length + '% ' + (i + 1) * 100 / c.length + '%').join(',') + ')';
        const size = { line: 'width:16px;height:4px;border-radius:2px', circle: 'width:9px;height:9px;border-radius:50%' }[it.shape] || 'width:12px;height:12px;border-radius:3px';
        return '<div class="fm-item fm-item-layer" data-type="layer"><span class="fm-swatch"><i style="' + size + ';background:' + fill + '"></i></span>' + esc(F.t(it.title)) + '</div>';
      } else if (it.type === 'circles') {
        const [lo, hi] = it.domain || [0, 1], color = (it.colors || ['#888'])[0];
        body = '<div style="display:flex;align-items:flex-end;gap:7px;margin-top:3px">' + (it.sizes || [[6, lo], [18, (lo + hi) / 2], [30, hi]]).map(([px, v]) =>
          '<div style="display:flex;flex-direction:column;align-items:center;min-width:30px"><div style="width:' + px + 'px;height:' + px + 'px;border-radius:50%;background:' + color + '"></div><span style="font-size:8.5px;margin-top:4px">' + F.util.num(v) + '</span></div>').join('') + '</div>';
      } else {
        const colors = it.type === 'opacity' ? ['rgba(80,80,80,.12)', 'rgba(80,80,80,.92)'] : it.colors || F.colorby.RDYLGN;
        body = '<div style="height:7px;border-radius:2px;margin:3px 0 2px;background:linear-gradient(to right,' + colors.join(',') + ')"></div>' + ticks(it.domain || [0, 1]);
      }
      return '<div class="fm-item" data-type="' + it.type + '"><h4>' + esc(F.t(it.title)) + '</h4>' + body + '</div>';
    }
    template() { return '<div class="fm-legend-box" data-role="box" style="display:none"></div>'; }
    subscribe() {
      if (this.options.follow ?? !(this.options.items || []).length) F.on('colorby', (scale) => this.follow(scale));
      F.on('legend', (e) => this.set(e.key, e.item));
      F.on('layers', () => this.render());   // a layer was switched
    }
    /** Shows the legend of a colour scale of FancyMaps.colorby. */
    follow(scale) {
      const title = scale.label || F.util.label(scale.key);
      const item = scale.categories ? { type: 'categories', title, categories: scale.categories }
        : { type: 'ramp', title, colors: scale.ramp, domain: scale.domain };
      this.set('color', item);
    }
    /** Adds, replaces or (item null) removes an item by key. */
    set(key, item) {
      this.items = this.items.filter((i) => i.key !== key);
      if (item) this.items[key === 'color' ? 'unshift' : 'push']({ key, ...item });
      this.render();
    }
    /** Items to draw: those of layers on the map, without a second copy of the scale in use. */
    shown() {
      const map = this.map || F.mainMap, chosen = this.items.find((i) => i.key === 'color');
      const on = (id) => map.getLayer(id) && map.getLayoutProperty(id, 'visibility') !== 'none';
      return this.items.filter((i) => !(i.layers && map && map.getLayer && !i.layers.some(on)) && (i === chosen || !chosen || i.type !== chosen.type || i.title !== chosen.title));
    }
    render() {
      if (!this.element) return;
      const box = this.$('box');
      const items = this.shown();
      box.innerHTML = items.map((it) => this.item(it)).join('');
      box.style.display = items.length ? 'block' : 'none';
    }
  }
  F.Legend = F.panels.legend = Legend;
})(typeof window !== 'undefined' ? window : globalThis);
