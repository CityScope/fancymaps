/* Legend: colour ramps with their end values, categories, layer names, circle sizes and opacity; follows 'colorby' when asked. Items with `layers` show while one is on the map. */
(function (root) {
  'use strict';
  const F = root.FancyMaps = root.FancyMaps || {};

  class Legend extends F.Panel {
    constructor(options) {
      super(options);
      this.items = (this.options.items || []).slice();
    }
    /** One item's html by type: 'ramp', 'categories', 'layer', 'circles', 'opacity', 'arrows' or 'raster' (see legend_more.js). */
    item(it) {
      const more = F.legendItems && F.legendItems[it.type];
      if (more) return more.call(this, it);
      const esc = F.util.esc, scale = it.type === 'ramp' && it.domain && it.digits == null ? F.util.scaled(it.domain, it.unit) : { unit: it.unit, by: 1 };
      const num = (v) => (it.digits != null ? v.toFixed(it.digits) : F.util.num(v / scale.by));
      const ticks = (d) => '<div style="display:flex;justify-content:space-between;font-size:8.5px"><span>' + num(d[0]) + '</span>' +
        (d.length > 2 ? '<span>' + num(d[1]) + '</span>' : '') + '<span>' + num(d[d.length - 1]) + '</span></div>';
      let body = '';
      if (it.type === 'categories') {
        const pairs = Array.isArray(it.categories) ? it.categories : Object.entries(it.categories);
        body = pairs.map(([v, c]) => this.swatch(it.labels && it.labels[v] ? F.t(it.labels[v]) : F.t(v), c)).join('');
      } else if (it.type === 'layer') {
        const c = it.colors, fill = c.length < 2 ? c[0] : 'linear-gradient(to right,' + c.map((x, i) => x + ' ' + i * 100 / c.length + '% ' + (i + 1) * 100 / c.length + '%').join(',') + ')';
        const size = { line: 'width:16px;height:4px;border-radius:2px', circle: 'width:9px;height:9px;border-radius:50%' }[it.shape] || 'width:12px;height:12px;border-radius:3px';
        const paint = it.dash ? 'width:18px;height:0;border-top:3px dashed ' + c[0] : size + ';background:' + fill;
        return '<div class="fm-item fm-item-layer" data-type="layer"><span class="fm-swatch"><i style="' + paint + '"></i></span>' + esc(F.t(it.title)) + '</div>';
      } else if (it.type === 'circles') {
        const [lo, hi] = it.domain || [0, 1], color = (it.colors || ['#888'])[0];
        body = '<div style="display:flex;align-items:flex-end;gap:7px;margin-top:3px">' + (it.sizes || [[6, lo], [18, (lo + hi) / 2], [30, hi]]).map(([px, v]) =>
          '<div style="display:flex;flex-direction:column;align-items:center;min-width:30px"><div style="width:' + px + 'px;height:' + px + 'px;border-radius:50%;background:' + color + '"></div><span style="font-size:8.5px;margin-top:4px">' + F.util.num(v) + '</span></div>').join('') + '</div>';
      } else {
        const colors = it.type === 'opacity' ? ['rgba(80,80,80,.12)', 'rgba(80,80,80,.92)'] : it.colors || F.colorby.RDYLGN;
        const domain = it.domain || [0, 1], span = domain[1] - domain[0] || 1;
        const stops = it.stops ? it.stops.map(([v, c]) => c + ' ' + (100 * (v - domain[0]) / span).toFixed(1) + '%') : colors;
        body = '<div style="height:7px;border-radius:2px;margin:3px 0 2px;background:linear-gradient(to right,' + stops.join(',') + ')"></div>';
        body += it.limits ? this.limitTicks(it, num) : ticks(domain);
      }
      if (it.missing && it.type !== 'layer') body += this.swatch(F.t('common.nodata'), it.missing);
      let title = F.t(it.title);
      if (it.unit && title.endsWith(' ' + it.unit)) title = title.slice(0, -it.unit.length - 1);   // height_m in m
      return '<div class="fm-item" data-type="' + it.type + '"><h4>' + esc(title + (scale.unit ? ' (' + scale.unit + ')' : '')) + '</h4>' + body + '</div>';
    }
    swatch(text, color) {
      return '<div><span style="display:inline-block;width:11px;height:11px;border-radius:3px;margin-right:5px;background:' + color + '"></span>' + F.util.esc(text) + '</div>';
    }
    /** The ends of a threshold ramp and its limits, each at its place. */
    limitTicks(it, num) {
      const [lo, hi] = it.domain, at = (v) => (100 * (v - lo)) / (hi - lo || 1);
      const marks = it.limits.map((v) => '<span style="position:absolute;left:' + at(v).toFixed(1) + '%;transform:translateX(-50%);font-weight:700">' + num(v) + '</span>').join('');
      const near = (v) => it.limits.some((l) => Math.abs(at(l) - at(v)) < 22);
      return '<div style="position:relative;height:11px;font-size:8.5px">' + (near(lo) ? '' : '<span style="position:absolute;left:0">' + num(lo) + '</span>') + marks +
        (near(hi) ? '' : '<span style="position:absolute;right:0">' + num(hi) + '</span>') + '</div>';
    }
    template() { return '<div class="fm-legend-box" data-role="box" style="display:none"></div>'; }
    subscribe() {
      if (this.options.follow ?? !(this.options.items || []).length) F.on('colorby', (scale) => this.follow(scale));
      F.on('legend', (e) => this.set(e.key, e.item));
      F.on('layers', () => this.render());   // a layer was switched
      if (F.dark) F.dark.watch(() => this.render());
    }
    /** Shows the legend of a colour scale of FancyMaps.colorby. */
    follow(scale) {
      const title = scale.label || F.util.label(scale.key);
      const item = scale.categories ? { type: 'categories', title, categories: scale.categories }
        : { type: 'ramp', title, colors: scale.ramp, domain: scale.domain };
      for (const k of ['unit', 'digits', 'labels', 'missing', 'limits', 'stops']) if (scale[k] != null) item[k] = scale[k];
      if (!scale.layer) return this.set('color', item);
      this.set('color:' + scale.layer, { ...item, layers: ['fm:' + scale.layer, 'fm:' + scale.layer + '-3d'], own: scale.layer });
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
      const on = (id) => (F.page && F.page.has(id) ? F.page.isShown(id) : map.getLayer(id) && map.getLayoutProperty(id, 'visibility') !== 'none');
      const painted = this.items.filter((i) => i.own).map((i) => 'fm:' + i.own);
      const fixed = this.items.filter((i) => i.fixed).map((i) => i.own);
      const replaced = (i) => !i.own && i.layers && ['ramp', 'categories', 'layer'].includes(i.type) && i.layers.every((id) => painted.includes(id.replace(/-3d$/, '')));
      const list = this.items.filter((i) => !(i.layers && map && map.getLayer && !i.layers.some(on)) && !replaced(i) && (i.fixed || !fixed.includes(i.own)) &&
        (i === chosen || !chosen || i.type !== chosen.type || i.title !== chosen.title));
      const same = (i) => JSON.stringify({ ...i, key: 0, own: 0, layers: 0 });
      return list.filter((i, n) => !i.own || list.findIndex((o) => o.own && same(o) === same(i)) === n);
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
