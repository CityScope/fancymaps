/* Legend entries of arrows, depths and rasters. */
(function (root) {
  'use strict';
  const F = root.FancyMaps = root.FancyMaps || {};
  const L = F.legendItems = F.legendItems || {};
  const head = (it) => '<h4>' + F.util.esc(F.t(it.title) + (it.unit ? ' (' + it.unit + ')' : '')) + '</h4>';
  /** "0–15 km": a range of metres, in km from 1000 on. */
  const range = (r) => {
    const s = F.util.scaled(r, 'm'), num = (v) => F.util.num(v / s.by);
    return (r[1] - r[0] < 0.05 * Math.abs(r[1]) ? num(r[1]) : num(r[0]) + '–' + num(r[1])) + ' ' + s.unit;
  };

  /** The grey of an arrow set, mirrored in dark mode. */
  F.arrowColor = (gray, dark) => {
    const g = Math.round(255 * (dark ? 1 - gray : gray));
    return 'rgb(' + g + ',' + g + ',' + g + ')';
  };
  L.arrows = function (it) {
    const color = F.arrowColor(it.gray, F.dark && F.dark.is()), w = it.width;
    const dash = it.dash ? ' stroke-dasharray="' + it.dash.map((v) => v * w).join(',') + '"' : '';
    const line = (x1, y1, x2, y2, d) => '<line x1="' + x1 + '" y1="' + y1 + '" x2="' + x2 + '" y2="' + y2 + '" stroke="' + color + '" stroke-width="' + w + '"' + (d || '') + ' style="stroke:' + color + '"/>';
    const head = (x, s) => line(x - 6 * s, 3, x, 8) + line(x - 6 * s, 13, x, 8);
    let ends;
    if (it.style === 'dimension') ends = line(3, 3, 3, 13) + line(37, 3, 37, 13);
    else ends = head(37, 1) + (it.bidirectional ? head(3, -1) : '');
    return '<div class="fm-item" data-type="arrows"><div style="display:flex;align-items:center;gap:6px"><svg width="40" height="16">' + line(3, 8, 37, 8, dash) + ends + '</svg><span>' +
      F.util.esc(F.t(it.title)) + '</span></div>' + (it.length ? '<div style="font-size:10px">' + range(it.length) + '</div>' : '') + '</div>';
  };
  L.depth = function (it) {
    const size = { line: 'width:16px;height:4px', circle: 'width:9px;height:9px;border-radius:50%' }[it.shape] || 'width:12px;height:12px;border-radius:3px';
    const swatch = it.colors ? '<span style="display:inline-block;margin-right:5px;' + size + ';background:' + it.colors[0] + '"></span>' : '';
    return '<div class="fm-item" data-type="depth"><h4>' + swatch + F.util.esc(F.t(it.title)) + '</h4><div>' + F.util.esc(F.t(it.from === 'sea' ? 'common.depthsea' : 'common.depth')) + ': ' + range(it.range) + '</div></div>';
  };
  L.raster = function (it) {
    const top = Math.max(1, ...it.hist), n = it.hist.length, at = (t) => F.colorby.at(it.colors, t);
    const bars = it.hist.map((v, i) => '<i style="flex:1;height:' + Math.round(26 * v / top) + 'px;background:' + at((i + 0.5) / n) + '"></i>').join('');
    return '<div class="fm-item" data-type="raster">' + head(it) + '<div style="display:flex;align-items:flex-end;height:26px;min-width:120px">' + bars + '</div>' +
      '<div style="height:7px;background:linear-gradient(to right,' + it.colors.join(',') + ')"></div><div style="display:flex;justify-content:space-between;font-size:8.5px"><span>' +
      F.util.num(it.domain[0]) + '</span><span>' + F.util.num(it.domain[1]) + '</span></div></div>';
  };
  L.raster_classes = function (it) {
    const rows = Object.entries(it.categories).map(([name, color], i) => '<div style="display:flex;align-items:center;gap:5px"><span style="width:11px;height:11px;border-radius:3px;background:' + color + '"></span><span style="flex:1">' +
      F.util.esc(F.t(name)) + '</span><span style="width:36px;height:6px;display:flex"><i style="width:' + Math.round(100 * it.shares[i]) + '%;background:' + color + '"></i></span></div>').join('');
    return '<div class="fm-item" data-type="raster_classes">' + head(it) + rows + '</div>';
  };
})(window);
