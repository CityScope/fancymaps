/* Ranking tab: column files, the tab itself, the features under the map centre, and the virtual list with its search. Inside one closure holding CFG, DATA, COLS and render(). */
//__PART 0
  function gunzipJson(url) {
    return fetch(url).then(function(r) { if (!r.ok) throw new Error(r.status); return r.arrayBuffer(); }).then(function(buf) {
      var u8 = new Uint8Array(buf);
      if (u8[0] === 0x1f && u8[1] === 0x8b && typeof DecompressionStream !== 'undefined') return new Response(new Blob([buf]).stream().pipeThrough(new DecompressionStream('gzip'))).json();
      return JSON.parse(new TextDecoder().decode(u8));
    });
  }
  function loadCols() {
    if (COLS !== null) return;
    COLS = false;
    fetch(CFG.dir + '/ranking_cols/columns.json').then(function(r) { return r.ok ? r.json() : null; }).then(function(m) { COLS = m || false; if (m) render(); }).catch(function() {});
  }
  function colValues(lvl, i) {   // the column's values aligned with DATA.levels[lvl]; null while loading / unavailable
    var k = lvl + '/' + i;
    if (colCache[k] === undefined) {
      colCache[k] = null;
      gunzipJson(CFG.dir + '/ranking_cols/' + lvl + '/' + i + '.json.gz').then(function(a) { colCache[k] = a; render(); }).catch(function() { colCache[k] = false; render(); });
    }
    return colCache[k];
  }
  // Columns added by the page through window.__rkExtraCols(level, rows) -> [{name, values (aligned with rows), pct, relative}] (the  maps' scenarios:
  // score, change and investment per person of each scenario). They take the place of ranking_cols entries, so every ranking option works on them.
  var extraIdx = {}, extraFor = null;
  function mergeExtra(lvl) {
    if (!window.__rkExtraCols || !DATA) return;
    var ex = window.__rkExtraCols(lvl, DATA.levels[lvl] || []) || [];
    if (!COLS && !ex.length) return;
    if (!COLS) COLS = {columns: [], levels: {}, pct: [], relative: []};
    if (extraFor !== COLS) { extraIdx = {}; extraFor = COLS; }
    var keep = {}; ex.forEach(function(e) { keep[e.name] = true; });
    var Lold = COLS.levels[lvl] || [];
    Object.keys(extraIdx).forEach(function(nm) {   // columns the page no longer offers (another pair of scenarios chosen) leave the list
      if (keep[nm]) return;
      var at = Lold.indexOf(extraIdx[nm]); if (at >= 0) Lold.splice(at, 1);
    });
    if (!ex.length) return;
    ex.forEach(function(e) {
      var i = extraIdx[e.name];
      if (i === undefined || COLS.columns[i] !== e.name) { i = COLS.columns.length; COLS.columns.push(e.name); extraIdx[e.name] = i; }
      COLS.pct[i] = e.pct || 0; COLS.relative[i] = e.relative !== false;
      (COLS.labels || (COLS.labels = {}))[i] = e.name;   // shown as given (the page's own labels would reword it)
      var L = COLS.levels[lvl] || (COLS.levels[lvl] = []);
      if (L.indexOf(i) < 0) L.push(i);
      colCache[lvl + '/' + i] = e.values;
    });
  }
  function esc(s) { return String(s).replace(/[&<>]/g, function(c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;'}[c]; }); }
  function addTab() {
    var tabs = document.querySelector('#statsPanel .statsTabBtn'); tabs = tabs && tabs.parentNode;
    if (!tabs || document.getElementById('statsTab_ranking')) return !!document.getElementById('statsTab_ranking');
    var btn = document.createElement('button'); btn.className = 'statsTabBtn'; btn.setAttribute('data-tab', 'ranking'); btn.textContent = 'Ranking';
    tabs.insertBefore(btn, tabs.firstChild);
    var panel = document.createElement('div'); panel.id = 'statsTab_ranking'; panel.className = 'statsTabPanel'; panel.style.display = 'none';
    var last = document.querySelector('#statsPanel .statsTabPanel'); last.parentNode.appendChild(panel);
    btn.addEventListener('click', function() {
      window.__statsTab = 'ranking';
      document.querySelectorAll('.statsTabBtn').forEach(function(b) { b.classList.remove('active'); }); btn.classList.add('active');
      document.querySelectorAll('.statsTabPanel').forEach(function(p) { p.style.display = 'none'; }); panel.style.display = 'block';
      render();
    });
    hook(); btn.click();
    return true;
  }
  var hooked = null;
  // The panel's own code may run after this one (on a slow connection it waits for the statistics) and then sets its tab and its drawing function: they are taken over again.
  function hook() {
    if (hooked && window.__renderActiveTab === hooked) return false;
    var orig = window.__renderActiveTab;
    hooked = window.__renderActiveTab = function() { if (window.__statsTab === 'ranking') { render(); return; } if (orig) orig(); };
    return true;
  }
  function rehook() {
    var btn = document.querySelector('.statsTabBtn[data-tab="ranking"]');
    if (!btn || !document.getElementById('statsTab_ranking') || !hook()) return;
    if (btn.classList.contains('active') && window.__statsTab !== 'ranking') btn.click();
  }
//__PART 1
  var centreCache = {sig: null, fs: []};
  window.__centreFeatures = function(m) {
    if (m.isMoving && m.isMoving()) return centreCache.fs;
    var c = m.getCenter(), sig = c.lng.toFixed(6) + ',' + c.lat.toFixed(6) + ',' + m.getZoom().toFixed(3), fs = [];
    if (sig === centreCache.view && Date.now() - centreCache.t < 3000) return centreCache.fs;   // same view: skip even the layer scan
    var view = sig;
    var all = m.getLayersOrder ? m.getLayersOrder() : m.getStyle().layers.map(function(l) { return l.id; });
    var fills = all.filter(function(id) { var L = m.getLayer(id); return L && L.type === 'fill' && !/^__bm_/.test(id); });
    var ls = window.__liveLayers ? window.__liveLayers(m, fills, c) : fills;
    sig += '|' + ls.join(',');
    if (sig === centreCache.sig) { centreCache.view = view; centreCache.t = Date.now(); return centreCache.fs; }
    try { var pt = m.project(c); if (ls.length) fs = m.queryRenderedFeatures([[pt.x - 2, pt.y - 2], [pt.x + 2, pt.y + 2]], {layers: ls}); } catch (e) {}
    centreCache = {sig: sig, view: view, t: Date.now(), fs: fs};
    return fs;
  };
  function centreIds(m) {
    var ids = [];
    window.__centreFeatures(m).forEach(function(f) {
      var pr = f.properties || {};
      for (var k in pr) if (/^(geoid|id)$/i.test(k) && (typeof pr[k] === 'string' || typeof pr[k] === 'number') && String(pr[k]).length >= 2) ids.push(String(pr[k]));
    });
    return ids;
  }
  function rowByIds(rows, ids, state) {
    var best = null, bl = -1;
    (rows || []).forEach(function(r) {
      if (state && r.state !== state && (r.states || []).indexOf(state) < 0) return;
      var rid = r.id != null ? String(r.id) : null;
      if (rid && rid.length > bl && ids.some(function(v) { return v === rid || (v.length > rid.length && v.indexOf(rid) === 0); })) { best = r; bl = rid.length; }
    });
    return best;
  }
//__PART 2
  var fmtBig = function(v) { var a = Math.abs(v); return a >= 1e9 ? +(v / 1e9).toPrecision(3) + 'G' : a >= 1e6 ? +(v / 1e6).toPrecision(3) + 'M' : a >= 1e4 ? +(v / 1e3).toPrecision(3) + 'k' : a >= 100 ? String(+v.toPrecision(3)) : v.toFixed(1); };
//__PART 3
      var byScore = function(a, b) { return (b[key] - a[key]) || String(a.name).localeCompare(String(b.name)); };
      var rankIt = function(list, f) { __rankNumbers(list, sc, function(r, n) { r[f] = n; }); };
//__PART 4
      function draw() {
        spacer.innerHTML = __rankRows(list.scrollTop, list.clientHeight, RH, inScope.length, function(i) {
          var r = inScope[i];
          return '<div data-i="' + i + '" title="' + esc(lbl(r)) + '" style="position:absolute;left:0;right:0;top:' + (i * RH) + 'px;height:' + RH + 'px;box-sizing:border-box;padding:2px 6px;' + (i === hl ? 'background:#fff3c4;' : '') + '"><div style="display:flex;gap:6px;align-items:baseline;font:11px sans-serif;color:#444;white-space:nowrap;"><span style="display:flex;flex:1 1 auto;min-width:0;"><span style="flex:0 1 auto;min-width:0;overflow:hidden;text-overflow:ellipsis;"><b title="Rank with the active filters">' + r.__rkf + '.</b> ' + esc(shortName(r.name)) + '</span>' + (r.missing ? '<span class="rkMiss" title="Services probably missing" style="flex:none;color:#d9730d;padding:0 3px;">&#9888;</span>' : '') + (stLbl(r) ? '<span style="flex:none;color:#777;white-space:pre;" title="' + esc(stLbl(r)) + '"> ' + esc(stCode(stLbl(r))) + '</span>' : '') + '</span><b style="flex:none;' + (window.__rkHead ? 'min-width:40px;text-align:right;' : 'min-width:44px;text-align:right;') + '">' + sc(r) + '</b>' + tsCol(r) + (window.__rkRowCols ? window.__rkRowCols(r, level) : '') + '<span style="flex:none;min-width:' + (window.__rkHead ? 30 : 34) + 'px;text-align:right;color:#888;" title="Rank without filters (of ' + nAll + ')">#' + r.__rk0 + '</span></div>' +
            '<div style="height:8px;background:#eef1f4;border-radius:3px;overflow:hidden;"><div style="width:' + (100 * Math.abs(r[key]) / max) + '%;height:100%;background:' + (r[key] < 0 ? '#2e8b57' : '#3a6ea8') + ';"></div></div></div>';
        });
      }
      spacer.setAttribute('data-own-tip', '.rkFull');   // the text shown over cut words stays away (cliptext.js)
      spacer.addEventListener('click', function(e) {   // a tap shows the whole name
        var d = e.target.closest('[data-i]'), old = spacer.querySelector('.rkFull'), was = old && old.getAttribute('data-of'); if (old) old.remove(); if (!d || was === d.getAttribute('data-i')) return; d.removeAttribute('title');
        var b = document.createElement('div'); b.className = 'rkFull'; var full = inScope[+d.getAttribute('data-i')]; b.textContent = lbl(full);
        if (full.missing) { var w = document.createElement('div'); w.textContent = 'Services probably missing'; w.style.color = '#ffc078'; b.appendChild(w); }
        b.setAttribute('data-of', d.getAttribute('data-i')); b.style.cssText = 'position:absolute;left:4px;top:' + d.offsetTop + 'px;z-index:5;max-width:calc(100% - 8px);box-sizing:border-box;padding:4px 9px;border-radius:7px;background:#1f2933;color:#fff;font-size:12.5px;line-height:1.3;white-space:normal;box-shadow:0 2px 8px rgba(0,0,0,.3);'; spacer.appendChild(b);   // beside the rows, not in one: a row and its bar keep their size
        var move = window.__goToRow && window.__goToRow(level, full);
        if (move) {
          var g = document.createElement('button'); g.type = 'button'; g.className = 'rkGo'; g.textContent = 'Go to'; g.style.cssText = 'display:block;margin-top:5px;min-height:28px;padding:0 12px;border:0;border-radius:14px;background:#2b6cb0;color:#fff;font:600 12px system-ui,sans-serif;cursor:pointer';
          g.addEventListener('click', function(ev) { ev.stopPropagation(); b.remove(); move(); }); b.appendChild(g);
        }
        b.style.top = Math.max(list.scrollTop, Math.min(d.offsetTop, list.scrollTop + list.clientHeight - b.offsetHeight - 2)) + 'px';
      });
      function goTo(i) { hl = i; list.scrollTop = Math.max(0, i * RH - list.clientHeight / 2 + RH / 2); draw(); }
      list.addEventListener('scroll', draw); draw();
      var rkTry = 0; (function again() { if (rkTry++ < 40 && (!list.clientHeight || !spacer.children.length) && document.body.contains(list)) { draw(); requestAnimationFrame(again); } })();   // a phone lays the opened panel out a moment late: draw again until the list has a size
      window.addEventListener('orientationchange', function() { setTimeout(draw, 200); });
      if (window.ResizeObserver) { if (window.__rkRO) window.__rkRO.disconnect(); window.__rkRO = new ResizeObserver(function() { draw(); }); window.__rkRO.observe(list); }
      document.getElementById('rkTop').addEventListener('click', function() { hl = -1; list.scrollTop = 0; draw(); });
      document.getElementById('rkBot').addEventListener('click', function() { hl = -1; list.scrollTop = list.scrollHeight; draw(); });
      window.__rkGoCenter = function() {
        if (window.__statsTab !== 'ranking' || !window.__rkMap || document.activeElement === sInp) return;
        var m = window.__rkMap; if (m.getZoom() < 10) return;
        var ids = [];
        try { window.__centreFeatures(m).forEach(function(f) { var pr = f.properties || {}; for (var k in pr) { var v = pr[k]; if ((typeof v === 'string' || typeof v === 'number') && /^[0-9A-Za-z]{2,14}$/.test(String(v))) ids.push(String(v)); } }); } catch (e) {}
        var cid = window.__scopeCountyId && window.__scopeCountyId(), pid = window.__scopePlaceId && window.__scopePlaceId(), sk = window.__scopeStateKey && window.__scopeStateKey();
        var best = -1, bl = -1;
        inScope.forEach(function(r, i) {
          var rid = r.id != null ? String(r.id) : null;
          if (rid && ids.some(function(v) { return v === rid || (v.length > rid.length && v.indexOf(rid) === 0 && rid.length >= 2); }) && rid.length > bl) { best = i; bl = rid.length; }
        });
        if (best < 0) { var want = level === 'county' ? cid : level === 'place' ? pid : level === 'state' ? sk : null; if (want) best = inScope.findIndex(function(r) { return r.id === want || r.state === want; }); }
        if (best >= 0 && best !== hl) goTo(best);
      };
      function suggest() {
        var hits = __rankHits(sInp.value, inScope.length, function(i) { return lbl(inScope[i]); }, function(i) { return inScope[i].__rkf; }, sortUp);
        if (!hits) { sug.style.display = 'none'; return; }
        sug.innerHTML = hits.map(function(i) { return '<div data-i="' + i + '" style="padding:3px 6px;cursor:pointer;border-bottom:1px solid #f0f0f0;">' + inScope[i].__rkf + '. ' + esc(lbl(inScope[i])) + '</div>'; }).join('') || '<div style="padding:3px 6px;color:#888;">No match</div>';
        sug.style.display = 'block';
      }
      sInp.addEventListener('input', suggest);
      sInp.addEventListener('keydown', function(e) { if (e.key === 'Enter') { var f = sug.querySelector('[data-i]'); if (f) { goTo(+f.getAttribute('data-i')); sug.style.display = 'none'; } } });
      sug.addEventListener('mousedown', function(e) { var t = e.target.closest('[data-i]'); if (t) { e.preventDefault(); goTo(+t.getAttribute('data-i')); sug.style.display = 'none'; sInp.blur(); } });
      if (window.__rkGoCenter) setTimeout(window.__rkGoCenter, 0);
