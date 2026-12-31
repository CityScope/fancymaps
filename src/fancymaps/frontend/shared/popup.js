//__PART 0
/* Popup parts: FancyMaps.popup.kit. Plain functions with options and no texts of their own. Safe to load twice. */
(function (root) {
  'use strict';
  var F = root.FancyMaps = root.FancyMaps || {}, P = F.popup = F.popup || {};
  if (P.kit) return;
  var K = P.kit = {};

  /* ---- percentiles ---- */
  var sorted = typeof WeakMap !== 'undefined' ? new WeakMap() : null;
  function sortedOf(arr) {
    var s = sorted && sorted.get(arr);
    if (s) return s;
    s = Float64Array.from(arr.filter(function (x) { return x != null && isFinite(x); })).sort();
    if (sorted) sorted.set(arr, s);
    return s;
  }
  function lowerBound(s, v) { var lo = 0, hi = s.length; while (lo < hi) { var m = (lo + hi) >> 1; if (s[m] < v) lo = m + 1; else hi = m; } return lo; }
  function upperBound(s, v) { var lo = 0, hi = s.length; while (lo < hi) { var m = (lo + hi) >> 1; if (s[m] <= v) lo = m + 1; else hi = m; } return lo; }
  /** Percentile (0..100, ties count half) of v among the finite values of an array; null with fewer than 2. */
  K.pctInArray = function (arr, v) {
    if (!arr || v == null || !isFinite(v)) return null;
    var s = sortedOf(arr);
    if (s.length < 2) return null;
    return 100 * (lowerBound(s, v) + 0.5 * (upperBound(s, v) - lowerBound(s, v))) / s.length;
  };
  function inQuantiles(q, v) {
    if (!q || q.length < 2 || v == null || !isFinite(v)) return null;
    if (v <= q[0]) return 0;
    if (v >= q[q.length - 1]) return q.length - 1;
    var lo = 0, hi = q.length - 1;
    while (hi - lo > 1) { var m = (lo + hi) >> 1; if (q[m] <= v) lo = m; else hi = m; }
    var span = q[hi] - q[lo];
    var firstEq = lo; while (firstEq > 0 && q[firstEq - 1] === q[lo]) firstEq--;
    var lastEq = hi; while (lastEq < q.length - 1 && q[lastEq + 1] === q[hi]) lastEq++;
    if (span === 0) return (firstEq + lastEq) / 2;
    return lo + (v - q[lo]) / span;
  }
  /** The same from a quantile table q[0] = min ... q[n-1] = max. */
  K.pctInQuantiles = function (q, v) {
    var p = inQuantiles(q, v);
    return (p == null || !q) ? p : p * 100 / (q.length - 1);
  };
  root.__pctInArray = K.pctInArray; root.__pctInQuantiles = K.pctInQuantiles;

  /* ---- html pieces ---- */
  K.esc = function (t) { return String(t).replace(/[&<>"]/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]; }); };
  /** A number, through `format(v, key)` when given; a dash when missing. */
  K.number = function (v, key, format) {
    if (v == null || (typeof v === 'number' && !isFinite(v))) return '&ndash;';
    var own = root.__columnText ? root.__columnText(key, v) : null;
    if (own != null) return K.esc(own);
    if (typeof format === 'function') return format(v, key);
    return Number(v).toLocaleString('en-US', {maximumFractionDigits: 2});
  };
  /** A scope name in a few letters. */
  K.short = function (n) { n = String(n).replace(/ County$/, ''); return n.length > 13 ? n.slice(0, 12) + '\u2026' : n; };
  K.chip = function (p, title) {
    if (p == null) return '<span class="cpNone">&ndash;</span>';
    return '<span class="cpPct" title="' + K.esc(title || '') + '">' + Math.round(p) + '</span>';
  };
  /** A track with a mark at percentile p; '' without one. */
  K.bar = function (p, color) { return p == null ? '' : '<div class="cpTrack"><i style="left:' + Math.max(1, Math.min(99, p)).toFixed(0) + '%;background:' + color + '"></i></div>'; };
  K.head = function (title, sub) { return '<div class="cpHead"><div class="cpTitle">' + K.esc(title) + '</div><div class="cpSub">' + K.esc(sub) + '</div></div>'; };
  /** The headline figure: `text` in a box of `color`, a gradient with a mark at `at` (0..100 or null) and `meta` html under it. */
  K.hero = function (o) {
    return '<div class="cpHero"><div class="cpScore" style="background:' + o.color + '">' + o.text + '</div><div class="cpHeroR"><small>' + o.label + '</small>' +
      '<div class="cpGrad"><i style="left:' + (o.at == null ? 0 : Math.max(1, Math.min(99, o.at)).toFixed(0)) + '%"></i></div>' +
      '<div class="cpMeta">' + (o.meta || '') + '</div></div></div>';
  };
  /** A small figure; `name`, `value` and `bar` are html, `title` a tooltip. */
  K.tile = function (name, value, bar, title) {
    return '<div class="cpTile"><small' + (title == null ? '' : ' title="' + K.esc(title) + '"') + '>' + name + '</small><b>' + value + '</b>' + (bar || '') + '</div>';
  };

  /* ---- statistics list ---- */
  /** The group of a column among `groups` [[name, regex]]; `other` if none. */
  K.groupOf = function (key, groups, other) {
    for (var i = 0; i < groups.length; i++) if (groups[i][1].test(key)) return groups[i][0];
    return other;
  };
  /** Columns ordered by group, then label. */
  K.sortByGroup = function (keys, groups, labels, other) {
    var order = groups.map(function (g) { return g[0]; }).concat([other]);
    return keys.sort(function (a, b) {
      var ga = K.groupOf(a, groups, other), gb = K.groupOf(b, groups, other);
      return ga === gb ? (labels[a] < labels[b] ? -1 : 1) : order.indexOf(ga) - order.indexOf(gb);
    });
  };
  /** A list of columns under group headers. o: {labels, value(k) -> html, rank(k) -> {p, name} | null, title(rank) -> text, group(k) -> name}. */
  K.statList = function (keys, o) {
    var html = '', last = null;
    keys.forEach(function (k) {
      var g = o.group ? o.group(k) : '';
      if (g !== last && g) html += '<div class="cpGroupH">' + g + '</div>';
      last = g;
      var pp = o.rank(k);
      html += '<div class="cpStat"><span class="n">' + K.esc(o.labels[k]) + '</span><span class="v">' + o.value(k) + '</span><span class="pb" title="' + (pp ? o.title(pp) : '') + '">' + (pp ? '<i style="width:' + Math.round(pp.p) + '%"></i>' : '') + '</span><span class="pn">' + (pp ? Math.round(pp.p) : '') + '</span></div>';
    });
    return html;
  };
  /** A button that shows and hides `body`. `label(open, n)` is its html. */
  K.toggle = function (n, open, body, label) {
    var uid = 'cp' + Math.random().toString(36).slice(2);
    return '<button type="button" class="cpBtn" data-n="' + n + '" data-cp="' + uid + '">' + label(open, n) + '</button>' +
      '<div class="cpTableWrap" id="' + uid + '" style="display:' + (open ? 'block' : 'none') + '">' + body + '</div>';
  };
  K.flip = function (button, label) {
    var w = document.getElementById(button.getAttribute('data-cp')); if (!w) return;
    var shown = w.style.display !== 'none'; w.style.display = shown ? 'none' : 'block';
    button.innerHTML = label(!shown, button.getAttribute('data-n'));
  };
  /** Wires every show/hide button inside `el`. */
  K.wire = function (el, label) {
    el.querySelectorAll('.cpBtn').forEach(function (b) { b.addEventListener('click', function () { K.flip(b, label); }); });
  };

  /* ---- percentile scopes of the map ---- */
  /** Percentiles among the drawn features (of source layer `sl`, or all) that have the column; `id(feature)` tells them apart. */
  /** The plural of the name of a level. */
  K.plural = function (name) { return /[^aeiou]y$/.test(name) ? name.replace(/y$/, 'ies') : name + (/(s|x|sh|ch)$/.test(name) ? 'es' : 's'); };
  K.viewScope = function (map, sl, name, o) {
    o = o || {};
    var feats;
    if (sl) {
      var ids = map.getStyle().layers.filter(function (l) { return l['source-layer'] === sl && l.type === 'fill'; }).map(function (l) { return l.id; });
      feats = ids.length ? map.queryRenderedFeatures({layers: ids}) : [];
    } else feats = map.queryRenderedFeatures();
    var cache = {}, id = o.id || function (g) { return g.id || ''; };
    return {name: name, pct: function (k, v) {
      if (!cache[k]) { var a = [], seen = {}; feats.forEach(function (g) { var x = g.properties[k]; if (x == null || !isFinite(x)) return; var key = id(g) + '|' + x; if (seen[key]) return; seen[key] = 1; a.push(+x); }); cache[k] = a; }
      return cache[k].length > 5 ? K.pctInArray(cache[k], v) : null;
    }};
  };
  /** Percentiles among all of a level, from its quantile tables {column: q}. */
  K.quantileScope = function (tables, name) { return {name: name, pct: function (k, v) { return tables[k] ? K.pctInQuantiles(tables[k], v) : null; }}; };

  /* ---- the clicked shape ---- */
  /** Outlines a geometry, or an H3 `cell`, on the map; nothing clears it. o: {id, color, width}. */
  K.highlight = function (map, cell, geometry, o) {
    if (!map) return;
    o = o || {};
    var id = o.id || '__cell_highlight', data = {type: 'FeatureCollection', features: []}, paint = {'line-color': o.color || '#1f4e8c', 'line-width': o.width || 3, 'line-opacity': 0.95};
    /* a polygon of vector tiles is outlined from its own tiles ({source, layer, key, value}): the geometry of a click ends at the tile's edge */
    var t = o.tiles; if (map.getLayer(id + '_tiles')) map.removeLayer(id + '_tiles');
    if (t && t.value != null) {
      map.addLayer({id: id + '_tiles', type: 'line', source: t.source, 'source-layer': t.layer, filter: ['==', ['to-string', ['get', t.key]], String(t.value)], paint: paint, layout: {'line-join': 'round'}});
      cell = geometry = null;
    }
    if (geometry) {
      data.features.push({type: 'Feature', geometry: geometry, properties: {}});
    } else if (cell) {
      var ring = root.h3.cellToBoundary(cell, true);
      ring.push(ring[0]);
      data.features.push({type: 'Feature', geometry: {type: 'Polygon', coordinates: [ring]}, properties: {}});
    }
    if (!map.getSource(id)) {
      if (!cell && !geometry) return;
      map.addSource(id, {type: 'geojson', data: data});
      map.addLayer({id: id + '_line', type: 'line', source: id,
        paint: paint, layout: {'line-join': 'round'}});
    } else {
      map.getSource(id).setData(data);
    }
  };

  /* ---- the next coarser level of a polygon hierarchy ---- */
  /** The fill layer just coarser (lower minzoom) than the one of source layer `sl`, among those matching `prefix`. */
  K.parentLayer = function (map, sl, prefix) {
    var fills = map.getStyle().layers.filter(function (l) { return (l['source-layer'] || '').indexOf(prefix) === 0 && l.type === 'fill' && l.id.indexOf('__bgp_') !== 0; });
    var me = fills.filter(function (l) { return l['source-layer'] === sl; })[0]; if (!me) return null;
    var below = fills.filter(function (l) { return (l.minzoom || 0) < (me.minzoom || 0); }).sort(function (a, c) { return (c.minzoom || 0) - (a.minzoom || 0); });
    return below[0] || null;
  };
  /** Near-invisible layers of the parents of the `finest` levels, so that a click on one can read its parent. Once per map. */
  K.probeParents = function (map, finest, prefix) {
    if (map.__bgProbed) return; map.__bgProbed = true;
    finest.forEach(function (sl) {
      var me = map.getStyle().layers.filter(function (l) { return l['source-layer'] === sl && l.type === 'fill'; })[0]; if (!me) return;
      var p = K.parentLayer(map, sl, prefix); if (!p || map.getLayer('__bgp_' + p.id)) return;
      map.addLayer({id: '__bgp_' + p.id, type: 'fill', source: p.source, 'source-layer': p['source-layer'], minzoom: Math.max((me.minzoom || 0) - 0.5, 0), paint: {'fill-opacity': 0.003, 'fill-color': '#000'}});
    });
  };
  /** The probed parent feature under a place, or null. */
  K.parentFeature = function (map, lngLat) {
    var ids = map.getStyle().layers.filter(function (l) { return /^__bgp_/.test(l.id); }).map(function (l) { return l.id; });
    var hit = ids.length ? map.queryRenderedFeatures(map.project(lngLat), {layers: ids}) : [];
    return hit[0] || null;
  };

  /* ---- columns that arrive from small files: <folder>/index.json {layer: {buckets, q}}, <folder>/<layer>/<crc32(id) % buckets>.json ---- */
  var crcT = null;
  K.crc32 = function (str) {
    if (!crcT) { crcT = []; for (var n = 0; n < 256; n++) { var c = n; for (var k = 0; k < 8; k++) c = c & 1 ? 0xEDB88320 ^ (c >>> 1) : c >>> 1; crcT[n] = c >>> 0; } }
    var b = new TextEncoder().encode(String(str)), crc = 0xFFFFFFFF;
    for (var i = 0; i < b.length; i++) crc = crcT[(crc ^ b[i]) & 0xFF] ^ (crc >>> 8);
    return (crc ^ 0xFFFFFFFF) >>> 0;
  };
  /** {get(layer, id) -> promise of the columns or null, index() -> the index once read}. */
  K.lateColumns = function (folder) {
    var reading = null, index = null;
    return {
      index: function () { return index || {}; },
      get: function (layer, id) {
        if (!reading) reading = fetch(folder + '/index.json').then(function (r) { return r.ok ? r.json() : {}; }).catch(function () { return {}; });
        return reading.then(function (ix) {
          index = ix; var e = ix[layer]; if (!e || id == null || id === '') return null;
          return fetch(folder + '/' + layer + '/' + (K.crc32(id) % e.buckets) + '.json').then(function (r) { return r.ok ? r.json() : null; }).then(function (b) { return b && b[String(id)] || null; }).catch(function () { return null; });
        });
      }
    };
  };

  /* ---- a popup dragged by its header leaves its anchor and stays in the window ---- */
  var HEAD = '.h, .cpHead, .cpHero, .fm-card-head';
  K.draggable = function (popup, phone) {   // phone: the class of <html> under which the card is a bottom sheet, which may go down until its header
    var el = popup.getElement(); if (!el) return;
    el.classList.remove('fm-dragged'); if (el.fmDrag) return; el.fmDrag = true;   // a popup used again opens at its place
    K.addStyle('fmDragStyle', '.maplibregl-popup-content :is(' + HEAD + '){cursor:move;touch-action:none;user-select:none}' +
      '.maplibregl-popup.fm-dragged.fm-dragged.fm-dragged{position:fixed !important;left:var(--fm-x) !important;top:var(--fm-y) !important;right:auto !important;bottom:auto !important;transform:none !important}' +
      '.maplibregl-popup.fm-dragged .maplibregl-popup-tip{display:none !important}');
    var card = el.querySelector('.maplibregl-popup-content'), at = null; if (!card) return;
    function place(x, y) {
      var r = card.getBoundingClientRect(), z = el.currentCSSZoom || 1, sheet = phone && document.documentElement.classList.contains(phone);
      var keep = sheet ? Math.min(r.height, 70) : r.height;
      at = [Math.max(0, Math.min(x, root.innerWidth - r.width)), Math.max(0, Math.min(y, root.innerHeight - keep))];
      el.style.setProperty('--fm-x', at[0] / z + 'px'); el.style.setProperty('--fm-y', at[1] / z + 'px');
    }
    el.addEventListener('pointerdown', function (e) {
      if (e.button || !e.target.closest(HEAD) || e.target.closest('button,a,input,select,textarea,label')) return;
      var r = card.getBoundingClientRect(), dx = e.clientX - r.left, dy = e.clientY - r.top, x0 = e.clientX, y0 = e.clientY, moved = false, grip = e.target;
      function move(ev) {
        if (!moved && Math.abs(ev.clientX - x0) + Math.abs(ev.clientY - y0) < 4) return;
        if (!moved) { moved = true; el.classList.add('fm-dragged'); }
        place(ev.clientX - dx, ev.clientY - dy);
      }
      function up() { ['pointermove', 'pointerup', 'pointercancel'].forEach(function (t, i) { grip.removeEventListener(t, i ? up : move); }); }
      try { grip.setPointerCapture(e.pointerId); } catch (x) { return; }
      grip.addEventListener('pointermove', move); grip.addEventListener('pointerup', up); grip.addEventListener('pointercancel', up);
      e.preventDefault(); e.stopPropagation();
    });
    if (root.ResizeObserver) new root.ResizeObserver(function () { if (at && el.isConnected) place(at[0], at[1]); }).observe(card);
  };

  /* ---- open and close: one popup at a time ---- */
  /** {next() -> ticket, current(ticket), popup(), show(map, lngLat, html) -> popup, close()}. o: {className, maxWidth, onClose}. */
  K.single = function (o) {
    var popup = null, seq = 0;
    return {
      next: function () { return ++seq; },
      current: function (ticket) { return ticket === seq; },
      popup: function () { return popup; },
      close: function () { if (popup) popup.remove(); },
      show: function (map, lngLat, html) {
        if (popup) popup.remove();
        popup = new root.maplibregl.Popup({closeButton: true, closeOnClick: true, maxWidth: o.maxWidth, className: o.className});
        popup.setLngLat(lngLat).setHTML(html).addTo(map);
        K.draggable(popup);
        if (o.onClose) popup.on('close', o.onClose);
        return popup;
      }
    };
  };

  /* ---- cards with sections: a popup at the place, a sheet on a phone (by the page's CSS) ---- */
  K.cardHead = function (left, title, sub) { return '<div class="h">' + left + '<div class="t"><b>' + title + '</b>' + (sub ? '<small>' + sub + '</small>' : '') + '</div></div>'; };
  K.section = function (title, body, right) { return '<div class="s">' + (title ? '<h4>' + title + (right ? '<span>' + right + '</span>' : '') + '</h4>' : '') + body + '</div>'; };
  /** A labelled bar of `v` out of 100; above 100 a line marks 100. */
  K.factor = function (label, v) {
    return '<div class="f"><span>' + label + '</span><i' + (v > 100 ? ' class="hi"' : '') + ' style="--w:' + Math.max(0, Math.min(100, v || 0)) + '%' + (v > 100 ? ';--one:' + (1e4 / v).toFixed(1) + '%' : '') + '"></i><em>' + (v != null && isFinite(v) ? Math.round(v) : '–') + '</em></div>';
  };
  /** Black or white text on a colour (#rrggbb or rgb()). */
  K.ink = function (c) {
    var m = /(\d+)\D+(\d+)\D+(\d+)/.exec(c.replace(/^#(..)(..)(..)$/, function (_, a, b, d) { return [a, b, d].map(function (x) { return parseInt(x, 16); }).join(','); })) || [0, 90, 90, 90];
    return 0.299 * m[1] + 0.587 * m[2] + 0.114 * m[3] > 150 ? '#1f2933' : '#fff';
  };
  /** Adds a style sheet once. */
  K.addStyle = function (id, css) {
    if (document.getElementById(id)) return;
    var st = document.createElement('style'); st.id = id; st.textContent = css; document.head.appendChild(st);
  };
  /**
   * The one card of a page. o: {map(), className, body, css, styleId, avoid (id of a side panel), mobile (class of <html> on phones)}.
   * show(lngLat, html, wire(el, alive), onClose) -> popup; fit(popup) pans it (the open one by default) into view; drop() removes it.
   */
  K.cardShell = function (o) {
    var pop = null, seq = 0;
    function fit(p) {   // the whole card in view, clear of the bar at the top and of the side panel
      if (document.documentElement.classList.contains(o.mobile)) return;
      requestAnimationFrame(function () {
        var e = p.getElement(); if (!e || (e.classList && e.classList.contains('fm-dragged'))) return;   // dragged: the map stays
        var r = e.getBoundingClientRect(), W = root.innerWidth, H = root.innerHeight, side = document.getElementById(o.avoid), right = side && side.offsetWidth ? side.getBoundingClientRect().left - 10 : W - 10;
        var dy = r.top < 60 ? r.top - 60 : r.bottom > H - 14 ? r.bottom - H + 14 : 0, dx = r.right > right ? r.right - right : r.left < 10 ? r.left - 10 : 0;
        if (dx || dy) o.map().panBy([dx, dy], {duration: 250});
      });
    }
    function drop() { if (pop) { var p = pop; pop = null; p.remove(); } }
    function show(lngLat, html, wire, onClose) {
      K.addStyle(o.styleId, o.css);
      var m = o.map(), my = ++seq; drop();
      var p = pop = new root.maplibregl.Popup({closeButton: true, closeOnClick: true, maxWidth: 'none', className: o.className, offset: 12}).setLngLat(lngLat).setHTML('<div class="' + o.body + '">' + html + '</div>').addTo(m);
      p.on('close', function () { if (pop === p) pop = null; if (onClose) onClose(); });
      K.draggable(p, o.mobile);
      fit(p); if (wire) wire(p.getElement(), function () { return pop === p && my === seq; }); return p;
    }
    return {show: show, fit: function (p) { if (p || pop) fit(p || pop); }, drop: drop};
  };

  /* ---- look of the figure card: every colour and size is a CSS variable ---- */
  K.CSS = '.maplibregl-popup.cellPopup{z-index:10010;}.cellPopup .maplibregl-popup-content{padding:0;border-radius:var(--cp-radius,10px);box-shadow:0 4px 16px rgba(0,0,0,.25);overflow:hidden;}' +
    '.cellPopup .maplibregl-popup-close-button{font-size:16px;color:var(--cp-head-ink,#fff);right:4px;top:2px;}' +
    '.cp{font:var(--cp-font,12px/1.3 -apple-system,Segoe UI,Roboto,sans-serif);color:var(--cp-ink,#222);width:var(--cp-width,min(460px,92vw));}' +
    '.cpHead{background:var(--cp-head,#2b5f9e);color:var(--cp-head-ink,#fff);padding:7px 12px 6px;}' +
    '.cpTitle{font-weight:600;font-size:12.5px;margin-right:18px;} .cpSub{font-size:12px;opacity:.8;margin-top:1px;}' +
    '.cpKpis{display:flex;gap:8px;padding:8px 10px 2px;} .cpKpi{flex:1;border:1px solid #e6eaef;border-radius:8px;padding:5px 8px;background:#fafbfc;}' +
    '.cpKpi small{display:block;color:#778;font-size:12px;text-transform:uppercase;letter-spacing:.03em;}' +
    '.cpKpi b{font-size:16px;} .cpKpi .cpPcts{margin-top:2px;display:flex;flex-wrap:wrap;gap:0 8px;font-size:12px;color:#99a;}' +
    '.cpBtn{margin:6px 10px 6px;border:1px solid #d6dce3;border-radius:12px;background:#fff;cursor:pointer;padding:2px 10px;font:12px sans-serif;color:#456;}' +
    '.cpBtn:hover{background:#f2f5f9;} .cpTableWrap{max-height:var(--cp-list-height,260px);overflow-y:auto;border-top:1px solid #eef0f3;}' +
    '.cp table{border-collapse:collapse;width:100%;} .cp th{position:sticky;top:0;background:#f6f7f9;font-size:11.5px;text-transform:uppercase;color:#99a;font-weight:500;padding:3px 5px;text-align:right;border-bottom:1px solid #e8ebef;white-space:nowrap;z-index:1;}' +
    '.cp th:first-child{text-align:left;padding-left:10px;} .cp td{padding:2px 5px;border-bottom:1px solid #f3f4f6;text-align:right;white-space:nowrap;}' +
    '.cp td:first-child{text-align:left;padding-left:10px;white-space:normal;color:#333;} .cp td.cpVal{font-weight:600;}' +
    '.cp tr.cpGroup td{background:#fafbfc;color:var(--cp-group,#5b7ca6);font-weight:600;font-size:11.5px;text-transform:uppercase;letter-spacing:.04em;padding:3px 10px;text-align:left;}' +
    '.cpHero{display:flex;gap:10px;align-items:center;padding:10px 12px 4px;} .cpScore{min-width:54px;height:54px;border-radius:50%;outline:1.5px solid rgba(110,125,145,.7);outline-offset:2px;color:#fff;font:700 22px/54px sans-serif;text-align:center;text-shadow:0 1px 2px rgba(0,0,0,.35);}' +
    '.cpHeroR{flex:1;} .cpHeroR small,.cpTile small{display:block;color:#778;font-size:12px;text-transform:uppercase;letter-spacing:.03em;} .cpGrad{position:relative;height:6px;border-radius:3px;margin:5px 0 3px;background:var(--cp-gradient,linear-gradient(90deg,#d73027,#fee08b,#1a9850));} .cpGrad i,.cpTrack i{position:absolute;top:-3px;width:3px;height:12px;border-radius:2px;background:#222;margin-left:-1px;}' +
    '.cpMeta{display:flex;gap:10px;font-size:12px;color:#667;} .cpTiles{display:grid;grid-template-columns:repeat(3,1fr);gap:6px;padding:6px 10px 2px;} .cpTile{border:1px solid #e6eaef;border-radius:8px;padding:4px 7px;background:#fafbfc;} .cpTile b{font-size:13px;} .cpTrack{position:relative;height:3px;background:#e3e7ec;border-radius:2px;margin:6px 0 2px;} .cpTrack i{top:-3px;height:9px;width:3px;}' +
    '.cpScenTab{margin:6px 10px 2px;width:calc(100% - 20px);font-size:12px;} .cpScenTab th{position:static;background:none;color:#99a;font-size:11.5px;text-transform:uppercase;padding:2px 4px;text-align:right;} .cpScenTab th:first-child,.cpScenTab td:first-child{text-align:left;padding-left:2px;} .cpScenTab td{padding:3px 4px;border-bottom:1px solid #f0f2f5;} .cpDot{display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:5px;vertical-align:-1px;}' +
    '.cpStat{display:flex;align-items:center;gap:6px;padding:3px 10px;border-bottom:1px solid #f3f4f6;font-size:12px;} .cpStat .n{flex:1;color:#333;} .cpStat .v{font-weight:600;min-width:54px;text-align:right;} .cpStat .pb{width:64px;height:5px;background:#e8ebef;border-radius:3px;position:relative;} .cpStat .pb i{position:absolute;left:0;top:0;bottom:0;border-radius:3px;background:var(--cp-bar,#7b97bf);} .cpStat .pn{width:24px;text-align:right;color:#99a;font-size:12px;}' +
    '.cpGroupH{background:#fafbfc;color:var(--cp-group,#5b7ca6);font-weight:600;font-size:11.5px;text-transform:uppercase;letter-spacing:.04em;padding:4px 10px;position:sticky;top:0;}' +
    '.cpPct{color:#99a;font-size:12px;} .cpNone{color:#ccc;} .cpRel{color:#889;font-weight:400;} .fmd .cpScore{padding:0 8px;border-radius:27px;}';

  /* ---- the figure card built from a configuration (fancymaps.Popup) ---- */
  function rankIn(scopes, key, v) {
    for (var i = 0; i < scopes.length; i++) { var p = null; try { p = scopes[i].pct(key, v); } catch (e) {} if (p != null) return {p: p, name: scopes[i].name}; }
    return null;
  }
  /** The built-in sections, each (ctx) -> html. ctx: {row, cfg, scopes, keys, label(k), value(k), rank(k), text(key, values)}. */
  K.sections = {
    head: function (c) { return K.head(c.title, c.subtitle); },
    hero: function (c) {
      var h = c.cfg.hero; if (!h) return '';
      var v = c.row[h.column], lo = h.domain[0], hi = h.domain[1], at = v == null || !isFinite(v) ? null : 100 * (v - lo) / ((hi - lo) || 1), r = c.rank(h.column);
      return K.hero({color: h.color || 'var(--cp-head,#2b5f9e)', text: c.value(h.column), label: K.esc(c.label(h.column)), at: at, meta: r ? '<span>' + K.esc(c.text('higher', r)) + '</span>' : ''});
    },
    tiles: function (c) {
      var list = (c.cfg.tiles || []).filter(function (k) { return c.row[k] != null; });
      return list.length ? '<div class="cpTiles">' + list.map(function (k) { var r = c.rank(k); return K.tile(K.esc(c.label(k)), c.value(k), K.bar(r && r.p, 'var(--cp-accent,#5b7ca6)')); }).join('') + '</div>' : '';
    },
    stats: function (c) {
      if (!c.keys.length) return '';
      var groups = (c.cfg.groups || []).map(function (g) { return [g[0], new RegExp(g[1], 'i')]; }), other = c.text('other'), labels = {};
      c.keys.forEach(function (k) { labels[k] = c.label(k); });
      var keys = groups.length ? K.sortByGroup(c.keys.slice(), groups, labels, other) : c.keys;
      var body = K.statList(keys, {labels: labels, value: c.value, rank: c.rank, title: function (r) { return K.esc(c.text('higher', r)); },
        group: groups.length ? function (k) { return K.esc(K.groupOf(k, groups, other)); } : null});
      return K.toggle(keys.length, !!c.cfg.expanded, body, function (open, n) { return K.esc(c.text(open ? 'hide' : 'show', {n: n})); });
    }
  };
  function fill(text, values) { return String(text).replace(/\{(\w+)\}/g, function (m, k) { return values && values[k] != null ? values[k] : m; }); }
  /** What the sections read, from the properties of a feature and a configuration. */
  var KEYS = {show: 'popup.show_all', hide: 'popup.hide_all', higher: 'popup.higher', view: 'popup.in_view', all: 'popup.all', other: 'popup.other'};
  /** The words of a card: cfg.texts over the page's text table. */
  K.words = function (own) {
    var out = {};
    Object.keys(KEYS).forEach(function (k) { out[k] = (own || {})[k] || (F.t ? F.t(KEYS[k]) : KEYS[k]); });
    return out;
  };
  K.context = function (row, cfg) {
    cfg = Object.assign({}, cfg, {texts: K.words(cfg.texts)});
    var shown = cfg.columns || Object.keys(row).filter(function (k) { return k.charAt(0) !== '_'; });
    var scopes = [];
    (cfg.percentiles || []).forEach(function (name) {
      if (name === 'view' && root.__map) scopes.push(K.viewScope(root.__map, null, cfg.texts.view));
      if (name === 'all' && cfg.quantiles) scopes.push(K.quantileScope(cfg.quantiles, cfg.texts.all));
    });
    var c = {row: row, cfg: cfg, scopes: scopes,
      title: cfg.title_column && row[cfg.title_column] != null ? row[cfg.title_column] : (cfg.title || ''),
      subtitle: cfg.subtitle_column && row[cfg.subtitle_column] != null ? row[cfg.subtitle_column] : (cfg.subtitle || ''),
      keys: shown.filter(function (k) { return row[k] != null && k !== cfg.title_column && k !== cfg.subtitle_column; }),
      label: function (k) { return (cfg.labels || {})[k] || String(k).replace(/_/g, ' '); },
      value: function (k) { var v = row[k], pairs = F.util && F.util.shares && F.util.shares(v); return pairs ? F.util.bars(pairs) : typeof v === 'number' || v == null ? K.number(v, k) : K.esc(v); },
      rank: function (k) { var v = row[k]; return typeof v === 'number' ? rankIn(scopes, k, v) : null; },
      text: function (key, values) { var v = values ? Object.assign({}, values) : {}; if (v.p != null) v.p = Math.round(v.p); return fill(cfg.texts[key], v); }};
    return c;
  };
  /**
   * The html of a configured card. cfg.sections names built-in or own sections (cfg.own {name: fn(ctx, kit)}), or are functions;
   * cfg.card(ctx, kit) replaces the whole card.
   */
  K.render = function (row, cfg) {
    K.addStyle('cellPopupStyle', K.CSS);
    wireOnce();
    var c = K.context(row, cfg), body;
    cfg = c.cfg;
    if (cfg.card) body = cfg.card(c, K);
    else body = (cfg.sections || ['head', 'hero', 'tiles', 'stats']).map(function (s) {
      var fn = typeof s === 'function' ? s : (cfg.own || {})[s] || K.sections[s];
      return fn ? fn(c, K) : '';
    }).join('');
    var style = Object.keys(cfg.style || {}).map(function (k) { return k + ':' + cfg.style[k]; }).join(';');
    return '<div class="cp fmd' + (cfg.css_class ? ' ' + K.esc(cfg.css_class) : '') + '"' + (style ? ' style="' + K.esc(style) + '"' : '') +
      ' data-hide="' + K.esc(cfg.texts.hide) + '" data-show="' + K.esc(cfg.texts.show) + '">' + body + '</div>';
  };
  var wired = false;
  function wireOnce() {   // the configured cards are put into popups by others: one listener for all their buttons
    if (wired) return; wired = true;
    document.addEventListener('click', function (e) {
      var b = e.target.closest && e.target.closest('.cp.fmd .cpBtn'); if (!b) return;
      var card = b.closest('.fmd');
      K.flip(b, function (open, n) { return K.esc(fill(card.getAttribute(open ? 'data-hide' : 'data-show'), {n: n})); });
    });
  }
})(typeof window !== 'undefined' ? window : globalThis);
