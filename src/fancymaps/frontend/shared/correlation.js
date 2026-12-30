/* The correlation panel: bars, scale, search, coverage and the local effect on the map (words are passed by the page). */
//__PART 0
function __wcorr(a, b, w) {
  var sw = 0, sa = 0, sb = 0, n = 0, i, wi;
  for (i = 0; i < a.length; i++) { wi = w[i]; if (!(wi > 0) || a[i] == null || b[i] == null || a[i] !== a[i] || b[i] !== b[i]) continue; sw += wi; sa += wi * a[i]; sb += wi * b[i]; n++; }
  if (n < 10 || sw <= 0) return null;
  var ma = sa / sw, mb = sb / sw, saa = 0, sbb = 0, sab = 0, da, db;
  for (i = 0; i < a.length; i++) { wi = w[i]; if (!(wi > 0) || a[i] == null || b[i] == null || a[i] !== a[i] || b[i] !== b[i]) continue; da = a[i] - ma; db = b[i] - mb; saa += wi * da * da; sbb += wi * db * db; sab += wi * da * db; }
  return saa > 0 && sbb > 0 ? {r: sab / Math.sqrt(saa * sbb), n: n} : null;
}
// Correlation of `target` with each column, and the same at equal `control` (its name in data, or null): [{name, r, partial, n}].
function __corRows(data, target, columns, w, df) {
  var T = data[target], dn = df ? data[df] : null, rows = [];
  if (!T || !w) return null;
  var rtz = dn ? __wcorr(T, dn, w) : null;
  columns.forEach(function(f) {
    if (f === target || !data[f]) return;
    var r = __wcorr(T, data[f], w); if (!r) return;
    var p = r.r, rz = dn && f !== df ? __wcorr(data[f], dn, w) : null;
    if (rtz && rz) { var den = Math.sqrt((1 - rtz.r * rtz.r) * (1 - rz.r * rz.r)); p = den > 1e-6 ? (r.r - rtz.r * rz.r) / den : null; }
    rows.push({name: f, r: r.r, partial: p, n: r.n});
  });
  return rows;
}
//__PART 1
// Rows of a signed value per name, bar from the middle: green above zero, red below.
function __corSignedList(list, key, labels, nameHead, valueHead) {
  var html = '<div style="display:flex;gap:8px;font-weight:600;color:#555;margin:2px 0;"><div style="flex:1.3;">' + nameHead + '</div><div style="flex:2;">' + valueHead + '</div></div>';
  list.forEach(function(v) {
    var x = Math.max(-1, Math.min(1, v[key])), pos = x >= 0;
    html += '<div style="margin:5px 0;"><div style="line-height:1.15;margin-bottom:2px;">' + (labels[v.name] || v.name) + '</div>' +
      '<div style="background:#e8ecf1;border-radius:3px;height:12px;position:relative;"><div style="position:absolute;left:50%;top:0;width:1px;height:12px;background:#888;"></div>' +
      '<div style="position:absolute;top:0;height:12px;border-radius:3px;background:' + (pos ? '#2e8b57' : '#c0392b') + ';' + (pos ? 'left:50%;' : 'right:50%;') + 'width:' + (Math.abs(x) * 50).toFixed(0) + '%;"></div></div>' +
      '<div style="font-size:10px;color:#555;">' + (pos ? '+' : '') + x.toFixed(2) + '</div></div>';
  });
  return html;
}
//__PART 2
// Where the effect of the chosen variable (as a factor of density's) is positive or negative: the points of the local fits on the map, green / red, larger for a stronger effect.
function __corClearLocal() {
  var m = window.__mainMap; if (!m || !m.getLayer) return;
  if (m.getLayer('corLocalLyr')) m.removeLayer('corLocalLyr');
  if (m.getSource('corLocalSrc')) m.removeSource('corLocalSrc');
}
function __corShowLocal(v) {
  var m = window.__mainMap; if (!m || !m.addSource) return;
  __corClearLocal();
  var L = v.local_map, f = L.lon.map(function(x, i) { return {type: 'Feature', properties: {i: L.influence[i]}, geometry: {type: 'Point', coordinates: [x, L.lat[i]]}}; });
  m.addSource('corLocalSrc', {type: 'geojson', data: {type: 'FeatureCollection', features: f}});
  m.addLayer({id: 'corLocalLyr', type: 'circle', source: 'corLocalSrc', paint: {'circle-radius': ['interpolate', ['linear'], ['abs', ['get', 'i']], 0, 4, 1.5, 22], 'circle-color': ['case', ['>=', ['get', 'i'], 0], '#2e8b57', '#c0392b'], 'circle-opacity': 0.55, 'circle-stroke-width': 1, 'circle-stroke-color': '#fff'}});
}
//__PART 3
// Ends of the bars: the biggest gain and effect of the variables that do not count people.
function __corScale(vars, other, measure) {
  var all = vars.concat(other ? vars.map(function(v) { return other[v.name]; }) : []);
  var isDens = function(v) { return window.__corPopColumn(v.name); };   // population / density columns do not set the scale of the bars: they would shrink every other column
  var sc = all.filter(function(v) { return !isDens(v); }); if (!sc.length) sc = all;
    var gmax = Math.max.apply(null, sc.map(function(v) { return Math.max(v.gain, 0); })) || 1, imax = Math.max.apply(null, sc.map(function(v) { return Math.min(Math.abs(measure === 'local' && v.local_influence ? v.local_influence[1] : v.influence), 1.5); })) || 1;   // of the bars on show: by place, the medians
  return {gmax: gmax, imax: imax};
}

// One bar of a variable in the measure on show ('gain', 'local' or 'influence'). o: {measure, gmax, imax, two, words}.
function __corBar(v, colour, o) {
  var measure = o.measure, gmax = o.gmax, imax = o.imax;
  if (measure === 'gain') {
    var gw = Math.min(100, Math.max(0, v.gain) / gmax * 100);
    return '<div style="flex:1;"><div style="background:#e8ecf1;border-radius:3px;height:12px;"><div style="background:' + colour + ';border-radius:3px;height:12px;width:' + gw.toFixed(0) + '%;"></div></div>' +
      '<div style="font-size:10px;color:#555;">+' + (100 * v.gain).toFixed(1) + o.r2 + '</div></div>';
  }
  if (measure === 'local' && v.local_influence) {   // (a column without the local fit shows its one effect for the whole area below) the effect of the variable at each place, as a factor of density's: the middle bar is the median, the pale band the 10th to 90th percentile of the people
    var q = v.local_influence;
    if (!q) return '<div style="flex:1;font-size:10px;color:#888;">&ndash;</div>';
    var cl = function(x) { return Math.max(-1.5, Math.min(1.5, x)); }, at = function(x) { return Math.max(0, Math.min(100, 50 + cl(x) / imax * 50)); };
    var lo = at(q[0]), hi = at(q[2]), md = at(q[1]);
    return '<div style="flex:1;"><div style="background:#e8ecf1;border-radius:3px;height:12px;position:relative;"><div style="position:absolute;left:50%;top:0;width:1px;height:12px;background:#888;"></div>' +
      '<div style="position:absolute;top:3px;height:6px;border-radius:3px;background:' + colour + ';opacity:.3;left:' + Math.min(lo, hi).toFixed(0) + '%;width:' + Math.abs(hi - lo).toFixed(0) + '%;"></div>' +
      '<div style="position:absolute;top:0;height:12px;border-radius:3px;background:' + (o.two ? colour : q[1] >= 0 ? '#2e8b57' : '#c0392b') + ';left:' + Math.min(50, md).toFixed(0) + '%;width:' + Math.abs(md - 50).toFixed(0) + '%;"></div></div>' +
      '<div style="font-size:10px;color:#555;">' + (q[1] >= 0 ? '+' : '') + q[1].toFixed(2) + o.times + (v.local_map ? ' (' + q[0].toFixed(2) + o.to + (q[2] >= 0 ? '+' : '') + q[2].toFixed(2) + ')' : '') + (v.local_km ? ' &middot; ' + v.local_km + ' km' : '') + (v.local_positive >= 0.005 && v.local_positive < 0.995 ? ' &middot; ' + o.positive(o.share(v.local_positive)) : '') + '</div></div>';   // the sign says it when it is the same everywhere
  }
  var inf = Math.max(-1.5, Math.min(1.5, v.influence)), iw = Math.min(50, Math.abs(inf) / imax * 50), pos = inf >= 0;
  return '<div style="flex:1;"><div style="background:#e8ecf1;border-radius:3px;height:12px;position:relative;"><div style="position:absolute;left:50%;top:0;width:1px;height:12px;background:#888;"></div>' +
    '<div style="position:absolute;top:0;height:12px;border-radius:3px;background:' + (o.two ? colour : pos ? '#2e8b57' : '#c0392b') + ';' + (pos ? 'left:50%;' : 'right:50%;') + 'width:' + iw.toFixed(0) + '%;"></div></div>' +
    '<div style="font-size:10px;color:#555;">' + (pos ? '+' : '') + v.influence.toFixed(2) + o.times + '</div></div>';
}
//__PART 4
// How much of the population the variable can be read for: the share of the people with a value at medium or high resolution (the cells the model uses; a value spread down from a coarse
// polygon says nothing about the cells inside it), or with a value at all when the variable has no resolution label. The dot is green from 80 %, amber from 50 %.
function __coverChip(v, pct, words) {
  if (v.cover_ok == null) return '';
  var c = v.cover_ok, col = c >= 0.8 ? '#2e8b57' : c >= 0.5 ? '#d89b00' : '#c0392b';
  var tip = words();
  return ' <span title="' + tip + '" style="font-size:10px;color:#666;white-space:nowrap;"><span style="display:inline-block;width:7px;height:7px;border-radius:50%;background:' + col + ';margin:0 2px 0 4px;"></span>' + pct(c) + '</span>';
}
//__PART 5
// The sticky heading with the ends of the scale.
function __corHead(nameHead, valueHead, ends) {
  var html = '<div style="display:flex;gap:8px;font-weight:600;color:#555;margin:2px 0;"><div style="flex:1.3;">' + nameHead + '</div><div style="flex:2;">' + valueHead + '</div></div>';
  html = '<div style="position:sticky;top:0;z-index:2;background:#fff;padding-bottom:3px;">' + html + '<div style="display:flex;gap:8px;font-size:10.5px;color:#555;font-variant-numeric:tabular-nums;"><div style="flex:1.3;"></div><div style="flex:2;"><div style="display:flex;justify-content:space-between;">' +
    ends.map(function(e) { return '<span style="flex:1;text-align:' + (e === ends[0] ? 'left' : e === ends[2] ? 'right' : 'center') + ';">' + e + '</span>'; }).join('') + '</div><div style="height:4px;border:solid #999;border-width:0 1px 1px 1px;background:linear-gradient(#999,#999) center/1px 100% no-repeat;"></div></div></div></div>';
  return html;
}

// One row per variable, with the bar of each side; rows of the local measure can be picked (window.__corSel).
function __corList(vars, d2, labels, coverChip, bar, measure) {
  var other = d2, html = '';
  vars.slice(0, 500).forEach(function(v) {   // every variable: the list scrolls
    var name = (labels[v.name] || v.name) + coverChip(v);
    if (!d2) { html += '<div data-cor="' + v.name + '" style="display:flex;gap:8px;align-items:center;margin:4px 0;' + (measure === 'local' && window.__corSel === v.name ? 'background:#fff3c4;' : '') + (measure === 'local' ? 'cursor:pointer;' : '') + '"><div style="flex:1.3;min-width:0;line-height:1.2;overflow-wrap:anywhere;">' + name + '</div><div style="flex:2;display:flex;">' + bar(v, '#3366cc') + '</div></div>'; return; }
    html += '<div data-cor="' + v.name + '" style="display:flex;gap:8px;align-items:center;margin:7px 0;' + (measure === 'local' && window.__corSel === v.name ? 'background:#fff3c4;' : '') + (measure === 'local' ? 'cursor:pointer;' : '') + '"><div style="flex:1.3;min-width:0;line-height:1.2;overflow-wrap:anywhere;">' + name + '</div>' +
      '<div style="flex:2;">' + bar(v, __SIDES[0]) + '<div style="height:3px;"></div>' + bar(other[v.name], __SIDES[1]) + '</div></div>';
  });
  return html;
}

// Marks the rows whose name holds the text searched and scrolls to the first.
function __corHighlight(host, q, labels) {
  var hits = [].slice.call(host.querySelectorAll('[data-cor]')).filter(function(el) { var n = el.getAttribute('data-cor'); return (labels[n] || '').toLowerCase().indexOf(q) >= 0 || n.toLowerCase().indexOf(q) >= 0; });
  hits.forEach(function(el) { el.style.background = '#ffe082'; el.style.borderRadius = '4px'; });
  if (hits.length) { var sc = host; while (sc && sc !== document.body && !(sc.scrollHeight > sc.clientHeight + 2 && /auto|scroll/.test(getComputedStyle(sc).overflowY))) sc = sc.parentElement; if (sc && sc !== document.body) sc.scrollTop += hits[0].getBoundingClientRect().top - sc.getBoundingClientRect().top - 60; }
}
//__PART 6
// a column that carries the same data as one above it under another name (another source of the same quantity) is not listed twice
function __dropSameColumns(vars, dd) {
  var wt = dd.population; if (!wt || vars.length < 2) return vars;
  var F = dd.__facts && dd.__facts.same;   // worked out when the columns were split into files (transitlos.map.lazy_stats): none has to be loaded for it
  if (F) { var on = {}; vars = vars.filter(function(v) { if ((F[v.name] || []).some(function(n) { return on[n]; })) return false; on[v.name] = 1; return true; }); return vars; }
  var step = Math.max(1, Math.floor(wt.length / 4000)), pick = function(a) { var o = []; for (var i = 0; i < a.length; i += step) o.push(a[i]); return o; }, w4 = pick(wt), kept = [], cs = [];
  vars.forEach(function(v) {
    var col = dd[v.name]; if (!col) { kept.push(v); return; }
    var c = pick(col), same = false;
    for (var j = 0; j < cs.length && !same; j++) { var r = __wcorr(c, cs[j], w4); if (r && Math.abs(r.r) >= 0.995) same = true; }
    if (!same) { kept.push(v); cs.push(c); }
  });
  return kept;
}
//__PART 7
// The held-out fit of the control alone and with the best variables, of one side or of both.
function __r2Summary(d, d2, sides, r2Line) {
  return '<div style="margin:4px 0 8px;">' + (d2 ? [d, d2].map(function(x, i) { return '<div style="display:flex;justify-content:space-between;gap:10px;margin:3px 0;">' + __swatch(i, sides[i]) + '<span style="white-space:nowrap;">' + r2Line(x) + '</span></div>'; }).join('') : r2Line(d)) + '</div>';
}
//__PART 8
window.__corPopColumn = function(name) { var s = String(name || ''); return !/share|rate|per_capita|percent/.test(s) && /(^|_)(density|population|pop|people|residents|workplaces)(_|$)/.test(s); };   // a column that counts people or workplaces, or their density
