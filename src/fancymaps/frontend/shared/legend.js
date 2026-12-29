/* Legend: short numbers, the zoom band on show and the circle-size key. */
//__PART 0
// Picks the resolution whose zoom band contains `z`, for legend text that
// tracks whichever resolution is actually being displayed at the current
// zoom. Falls back to the finest (highest-numbered) resolution if `z` is
// past every band's upper end (shouldn't happen -- bands partition the
// whole [0,25] range -- but keeps this defensive rather than returning
// undefined).
function __resForZoom(z) {
  var best = null;
  Object.keys(__circleZoomBands).forEach(function(resKey) {
    var band = __circleZoomBands[resKey];
    if (z >= band[0] && z <= band[1]) best = resKey;
  });
  if (best != null) return best;
  var keys = Object.keys(__circleZoomBands).map(Number);
  if (!keys.length) return null;
  // 2026-09-06 bug fix (live report -- circle legend showing a tiny max
  // value like "10" at very low zoom, when the huge res-5 circles actually
  // on screen hold thousands of people): `z` past every band means EITHER
  // zoomed in further than the finest resolution's band (rare, should keep
  // showing the finest res) OR zoomed OUT further than the coarsest
  // resolution's band lower bound (the common case at low zoom -- H3
  // resolution numbers increase with granularity, so the coarsest
  // resolution is the LOWEST key, not the highest). Picking `Math.max`
  // unconditionally always answered "finest resolution", so a low-zoom
  // legend was reading the finest resolution's tiny per-cell domain
  // instead of the coarse resolution's actual (huge) one.
  var minKey = Math.min.apply(null, keys), maxKey = Math.max.apply(null, keys);
  var belowAll = z < __circleZoomBands[String(minKey)][0];
  return String(belowAll ? minKey : maxKey);
}
//__PART 1
window.__fmtLegendNum = function(v, refAbs) {
  if (v == null || isNaN(v)) return '';
  var abs = Math.abs(v);
  if (abs === 0) return '0';
  var ref = (refAbs != null && isFinite(refAbs)) ? Math.abs(refAbs) : abs;
  var noDecimals = ref >= 100;
  // >=4-digit values get a k/M suffix instead of a long run of digits (e.g.
  // 12345 -> "12.3k", not "12,345") -- chosen from the VALUE's own
  // magnitude, not the group's, so a small sibling in a mixed-magnitude
  // legend (e.g. min=50 next to max=10050) still reads "50", not a
  // group-scale "0k". Only the decimals-or-not policy above is shared
  // across the group.
  // Bug fix: the tier decision must use the magnitude AFTER whatever
  // rounding will actually be displayed, not the raw value -- e.g. 999.6
  // with `noDecimals` true previously read `abs >= 1e3` as false (raw
  // 999.6 < 1000), fell through to the no-suffix path, and
  // `Math.round(999.6)` then printed "1,000" with no "k" at all, even
  // though every neighboring 4-digit value in the same legend got one.
  var tierAbs = noDecimals ? Math.round(abs) : abs;
  var scale = 1, suffix = '';
  if (tierAbs >= 1e6) { scale = 1e6; suffix = 'M'; }
  else if (tierAbs >= 1e3) { scale = 1e3; suffix = 'k'; }
  if (scale > 1) {
    var scaled = v / scale;
    if (noDecimals) {
      var rounded = Math.round(scaled);
      // A k-value that rounds up to a full 1000 belongs in the next
      // suffix tier (e.g. 999,999 -> "1M", not the confusing "1,000k").
      if (suffix === 'k' && Math.abs(rounded) >= 1000) return Math.round(v / 1e6) + 'M';
      return rounded.toLocaleString() + suffix;
    }
    // 3 significant figures: 2 decimals under 10, 1 decimal under 100, none above.
    var scaledAbs = Math.abs(scaled);
    var dec = scaledAbs >= 100 ? 0 : (scaledAbs >= 10 ? 1 : 2);
    var s = scaled.toFixed(dec);
    if (dec > 0) s = s.replace(/0+$/, '').replace(/\.$/, '');
    return s + suffix;
  }
  if (noDecimals) return Math.round(v).toLocaleString();
  if (abs >= 1) {
    // 1 decimal place, unless that rounds to a whole number (or the field is
    // already an integer) -- then show no decimal at all.
    var rounded1 = Math.round(v * 10) / 10;
    if (Math.abs(rounded1 - Math.round(rounded1)) < 1e-9) return Math.round(rounded1).toLocaleString();
    return rounded1.toFixed(1);
  }
  // abs < 1: a flat 1-decimal-place rule rounds anything under 0.05 to "0"
  // -- real bug found 2026-08-12, e.g. pop_density's true per-cell domain
  // sits in the 1e-6..1e-2 range, so its legend always read "0/0/0" no
  // matter the actual (correctly computed) min/mid/max. Scale the decimal
  // count to the value's own magnitude instead, keeping ~3 significant
  // figures at any scale, then trim trailing zeros.
  var decimals = Math.min(2, Math.max(1, 2 - Math.floor(Math.log10(abs))));
  var s = v.toFixed(decimals);
  s = s.replace(/0+$/, '').replace(/\.$/, '');
  return s === '' || s === '-' ? '0' : s;
};

function __updateCircleLegend(field) {
  // Item 1: mirror the opacity legend's unit-label treatment -- prefer the
  // circle-size <select>'s own selected <option> text (which already carries
  // the field's unit suffix via `field_label`/`field_unit_suffix`) over the
  // bare field name, falling back to the bare name if the select/option
  // can't be found for some reason.
  var circleSelect = document.getElementById('circleFieldSelect');
  var circleLabel = field || '';
  if (circleSelect) {
    for (var oi = 0; oi < circleSelect.options.length; oi++) {
      if (circleSelect.options[oi].value === field) { circleLabel = circleSelect.options[oi].textContent; break; }
    }
  }
  document.getElementById('circleLegendField').textContent = circleLabel;
  var domains = __radiusFieldDomains;
  // Bug fix (live user report): `window.__leafletMapRef` only exists on
  // the Folium renderer -- on MapLibre (`window.__mainMap`) this whole
  // branch was always skipped, so the legend stayed frozen at the FINEST
  // resolution's tiny per-cell domain no matter how far zoomed out, while
  // the circles themselves correctly grew (real per-resolution radius
  // expressions, computed separately server-side) -- exactly "circles get
  // bigger at low zoom but the legend numbers don't track them."
  var __zoomMapRef = window.__leafletMapRef || window.__mainMap;
  if (__zoomMapRef && Object.keys(__radiusFieldDomainsByRes).length) {
    var res = __resForZoom(__zoomMapRef.getZoom());
    if (res != null && __radiusFieldDomainsByRes[res]) domains = __radiusFieldDomainsByRes[res];
  }
  // The legend circles use the map's own radius function (the page's `__circleRadiusPx` and `__radiusRangeAt`, the ones that draw the circles): at the zoom on screen, for the field's domain
  // of the resolution drawn, times the "Circle size" slider. Three sizes: 4 %, 25 % and 100 % of the domain's top value; the circle is exactly as large as the same value on the map.
  var __zr = window.__leafletMapRef || window.__mainMap, __z = __zr ? __zr.getZoom() : 10;
  var __d = domains && field ? domains[field] : null, __d1 = (__d && __d[1] > 0) ? __d[1] : null, __vals = null;
  if (__d1 && typeof __circleRadiusPx === 'function' && typeof __radiusRangeAt === 'function' && (window.__circleLayerIds || []).length) {
    var __rs = __resForZoom(__z), __rid = null;
    (window.__circleLayerIds || []).forEach(function(id) { var m = /h3_(\d+)/.exec(id); if (m && m[1] === String(__rs)) __rid = id; });
    var __rr = __radiusRangeAt(__rid || window.__circleLayerIds[0], __z);
    __vals = [0.04, 0.25, 1].map(function(sh) { return sh * __d1; });
    ['circleLegendC1', 'circleLegendC2', 'circleLegendC3'].forEach(function(id, i) {
      var e = document.getElementById(id); if (!e) return;
      var d2 = 2 * __circleRadiusPx(__vals[i], __d1, __rr[1], __rr[0]);
      e.style.width = d2.toFixed(1) + 'px'; e.style.height = d2.toFixed(1) + 'px';
    });
  }
  if (!__vals) {   // no circle layers (Folium): the old three classes of an absolute scale
    var __legR = [3, 9, 15];
    __vals = __legR.map(function(r) { return Math.pow(10, (r - 2.5) / 3); });
  }
  __vals = __vals.map(function(v) { return Math.max(1, v); });   // a circle never stands for less than 1
  var refAbs = Math.max.apply(null, __vals);
  document.getElementById('circleLegendMin').textContent = __fmtLegendNum(__vals[0], refAbs);
  document.getElementById('circleLegendMid').textContent = __fmtLegendNum(__vals[1], refAbs);
  document.getElementById('circleLegendMax').textContent = __fmtLegendNum(__vals[2], refAbs);
}

