
<style>
.__csel-wrap { position: relative; display: inline-block; width: 100%; vertical-align: middle; }
.__csel-wrap-auto { width: auto; }
.__csel-btn {
  width: 100%; box-sizing: border-box; padding: 3px 22px 3px 6px;
  border: 1px solid #bbb; border-radius: 3px; background: #fff;
  cursor: pointer; font: inherit; white-space: nowrap; overflow: hidden;
  text-overflow: ellipsis; position: relative;
}
.__csel-btn:after {
  content: ''; position: absolute; right: 7px; top: 50%; width: 0; height: 0;
  border-left: 4px solid transparent; border-right: 4px solid transparent;
  border-top: 5px solid #666; transform: translateY(-2px);
}
.__csel-list {
  display: none; position: absolute; top: 100%; left: 0; min-width: 100%;
  z-index: 10000; background: #fff; border: 1px solid #bbb; border-radius: 3px;
  max-height: 260px; overflow-y: auto; box-shadow: 0 2px 10px rgba(0,0,0,.18);
  margin-top: 2px;
}
.__csel-list.__csel-open { display: block; }
.__csel-wrap.__csel-has-none { display: flex; align-items: center; gap: 6px; }
.__csel-wrap.__csel-has-none .__csel-btn { flex: 1 1 auto; min-width: 0; width: auto; }
.__csel-wrap.__csel-has-none .__csel-btn.__csel-off { color: #999; }
.__csel-on { margin: 0; flex: 0 0 auto; cursor: pointer; }
.__csel-item { padding: 4px 8px; cursor: pointer; white-space: nowrap; }
.__csel-filter { position: sticky; top: 0; z-index: 1; display: block; width: 100%; box-sizing: border-box; margin: 0; padding: 5px 8px; border: 0; border-bottom: 1px solid #ddd; font: 12px sans-serif; outline: none; background: #fafbff; }
.__csel-head { position: sticky; top: 0; z-index: 1; background: inherit; }
.__csel-tabs { display: flex; flex-wrap: wrap; gap: 4px; padding: 6px; border-bottom: 1px solid rgba(110,125,145,.3); }
.__csel-tab { padding: 3px 9px; border: 1px solid rgba(110,125,145,.55); border-radius: 12px; cursor: pointer; white-space: nowrap; font-size: 12px; line-height: 1.4; user-select: none; }
.__csel-tab[aria-selected=true] { background: #2b6cb0; border-color: #2b6cb0; color: #fff; }
.__csel-list.__csel-tabbed { width: 100%; min-width: min(240px, 80vw); max-height: min(360px, 60vh); }
.__csel-tabbed .__csel-item { white-space: normal; }
.ptlos-mobile .__csel-tab { padding: 7px 13px; border-radius: 18px; font-size: 14px; }
.ptlos-mobile .__csel-tabbed .__csel-item { padding: 9px 10px; }
.__csel-btn:focus-visible, .__csel-tab:focus-visible, .__csel-item:focus-visible { outline: 2px solid #2b6cb0; outline-offset: -2px; }
.__csel-item.__csel-sel { background: #eef2ff; font-weight: 600; }
.__csel-item:hover { background: #e5edff; }
</style>
<script>
(function() {
  var OPEN_CLASS = '__csel-open';
  var nativeValueDesc = Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, 'value');

  function closeAll(except) {
    document.querySelectorAll('.__csel-list.' + OPEN_CLASS).forEach(function(l) {
      if (l !== except) l.classList.remove(OPEN_CLASS);
    });
  }

  function enhance(sel) {
    if (!sel || sel.__cselDone || sel.disabled || !sel.parentNode) return;   // a select that was replaced before the observer ran is gone
    sel.__cselDone = true;

    // Bug fix (2026-09-04, live user report -- the top-center bar's score
    // reading squeezed into too little space): `.__csel-wrap`/`.__csel-btn`
    // used to force `width:100%` on every enhanced select unconditionally.
    // That's right for a stats-panel select (explicitly `style="width:100%"`
    // in its own markup, meant to fill its row), but wrong for a compact
    // inline select like the top-center bar's scenario/place pickers (no
    // width in their own style -- meant to size to their content) -- 100%
    // of a `display:flex` row's available space inflated them and left
    // little room for their flex sibling (the score reading) next to them.
    // Only fill width when the ORIGINAL select's own inline style actually
    // asked for it; otherwise size to content, like a native select would.
    var origStyle = sel.getAttribute('style') || '';
    var wantsFullWidth = /width\s*:\s*100%/.test(origStyle);
    var fontMatch = origStyle.match(/font\s*:\s*[^;]+/);
    var colorMatch = origStyle.match(/(?:^|;)\s*color\s*:\s*[^;]+/);

    var wrap = document.createElement('span');
    wrap.className = '__csel-wrap' + (wantsFullWidth ? '' : ' __csel-wrap-auto');
    sel.parentNode.insertBefore(wrap, sel);
    wrap.appendChild(sel);
    sel.style.position = 'absolute';
    sel.style.opacity = '0';
    sel.style.pointerEvents = 'none';
    sel.style.width = '1px';
    sel.style.height = '1px';

    var btn = document.createElement('div');
    btn.className = '__csel-btn';
    if (fontMatch) btn.style.font = fontMatch[0].split(':').slice(1).join(':').trim();
    if (colorMatch) btn.style.color = colorMatch[0].replace(/^;/, '').split(':').slice(1).join(':').trim();
    if (!wantsFullWidth) {
      btn.style.width = 'auto';
      btn.style.paddingRight = '20px';
      btn.style.border = 'none';
      btn.style.background = 'transparent';
    }
    var list = document.createElement('div');
    list.className = '__csel-list';
    wrap.appendChild(btn);
    wrap.appendChild(list);
    sel.tabIndex = -1;   // the box takes the keyboard focus, not the hidden select
    btn.tabIndex = 0; btn.setAttribute('role', 'button'); btn.setAttribute('aria-haspopup', 'listbox');
    function close() { list.classList.remove(OPEN_CLASS); btn.focus(); }

    // A select whose first option is "none" (Opacity by): the "none" option is replaced by a checkbox left of the box that switches the setting on and off, remembering the chosen column.
    var hasNone = sel.options.length > 1 && sel.options[0].value === 'none';
    var chk = null, lastIdx = hasNone ? 1 : 0, chosen = false;
    function current() {   // the column the switch turns on: the last one chosen, before that the one the page names (data-first), else the first
      if (!chosen && sel.getAttribute('data-first')) for (var k = 1; k < sel.options.length; k++) if (sel.options[k].value === sel.getAttribute('data-first')) return k;
      return lastIdx;
    }
    if (hasNone) {
      wrap.classList.add('__csel-has-none');
      chk = document.createElement('input');
      chk.type = 'checkbox'; chk.className = '__csel-on'; chk.title = sel.options[0].textContent;
      wrap.insertBefore(chk, btn);
      chk.addEventListener('click', function(e) { e.stopPropagation(); });
      chk.addEventListener('change', function() {
        var i = chk.checked ? current() : 0;
        if (sel.selectedIndex === i) return;
        nativeValueDesc.set.call(sel, sel.options[i].value);
        syncLabel();
        sel.dispatchEvent(new Event('change', {bubbles: true}));
      });
    }

    function syncLabel() {
      if (hasNone && sel.selectedIndex > 0) { lastIdx = sel.selectedIndex; chosen = true; }
      var opt = sel.options[hasNone ? current() : sel.selectedIndex];
      btn.textContent = opt ? opt.textContent : '';
      if (chk) { var on = sel.selectedIndex > 0; chk.checked = on; btn.classList.toggle('__csel-off', !on); }
    }

    function buildList() {
      list.innerHTML = '';
      list.classList.remove('__csel-tabbed');
      list.__cselFilter = null;
      var topics = [], picked = hasNone ? current() : sel.selectedIndex, first = null;
      // Column dropdowns: simplified list unless "Extended census" is on, ordered by relevance.
      var order = Array.prototype.map.call(sel.options, function(o, i) { return i; });
      var vals = Array.prototype.map.call(sel.options, function(o) { return o.value; });
      var isCol = window.__colOrderFor && /^(circleFieldSelect|opacitySelect|distMainSelect|distOverlaySelect|regFieldSelect|placeRankWeightSelect)$/.test(sel.id || '');
      if (isCol) {
        var head = vals[0] === 'none' ? [0] : [];
        var ordered = window.__colOrderFor(sel.id, vals.filter(function(v, i) { return head.indexOf(i) < 0; }));
        order = head.concat(ordered.map(function(v) { return vals.indexOf(v); }));
      }
      order.forEach(function(i) {
        var opt = sel.options[i];
        if (hasNone && i === 0) return;
        if (opt.hidden && i !== sel.selectedIndex) return;   // filtered out by the page
        if (isCol && window.__colVisible && i !== sel.selectedIndex && !window.__colVisible(opt.value, sel.id) && opt.value !== 'none') return;
        var item = document.createElement('div');
        item.className = '__csel-item' + (i === sel.selectedIndex ? ' __csel-sel' : '');
        item.textContent = opt.textContent;
        item.tabIndex = -1; item.setAttribute('role', 'option');
        // `sel.__cselTopic(option)`, set by the page, names the topic of an option as [order, label]; none: listed under every topic.
        var topic = sel.__cselTopic ? sel.__cselTopic(opt) : null;
        item.__topic = topic ? topic[1] : null;
        if (topic && !topics.some(function(t) { return t[1] === topic[1]; })) topics.push(topic);
        if (i === picked) first = item.__topic;
        item.addEventListener('click', function(e) {
          e.preventDefault();   // inside a <label> the click would be forwarded to the hidden native select and open its list
          e.stopPropagation();
          if (sel.selectedIndex !== i) {
            nativeValueDesc.set.call(sel, opt.value);
            syncLabel();
            sel.dispatchEvent(new Event('change', {bubbles: true}));
          }
          close();
        });
        list.appendChild(item);
      });
      var items = Array.prototype.slice.call(list.querySelectorAll('.__csel-item'));
      var head = document.createElement('div'); head.className = '__csel-head';
      var tabs = [], on = null, box = null;
      var fold = function(t) { return String(t).normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase(); };
      function show() {   // the items of the topic that is on; a search looks in every topic
        var q = box ? fold(box.value.trim()).split(/\s+/).filter(Boolean) : [];
        items.forEach(function(it) {
          var text = fold(it.textContent);
          var ok = q.length ? q.every(function(w) { return text.indexOf(w) >= 0; }) : !tabs.length || !it.__topic || it.__topic === on;
          it.style.display = ok ? '' : 'none';
        });
        tabs.forEach(function(t) { var is = !q.length && t.__topic === on; t.setAttribute('aria-selected', String(is)); t.tabIndex = t.__topic === on ? 0 : -1; });
      }
      function pick(topic) { on = topic; if (box) box.value = ''; show(); }
      if (items.length >= 8 && topics.length > 1) {
        list.classList.add('__csel-tabbed');
        var row = document.createElement('div'); row.className = '__csel-tabs'; row.setAttribute('role', 'tablist');
        topics.sort(function(a, b) { return a[0] - b[0]; }).forEach(function(t) {
          var tab = document.createElement('div'); tab.className = '__csel-tab'; tab.setAttribute('role', 'tab'); tab.textContent = t[1]; tab.__topic = t[1];
          tab.addEventListener('click', function() { pick(t[1]); });
          row.appendChild(tab); tabs.push(tab);
        });
        head.appendChild(row);
        on = first || topics[0][1];
      }
      if (items.length > 10) {   // a long list gets a text box: typing keeps the items that contain it; Enter takes the first one left
        box = document.createElement('input');
        box.type = 'search'; box.className = '__csel-filter'; box.placeholder = 'Filter the columns...'; box.autocomplete = 'off';
        head.appendChild(box);
        box.addEventListener('input', show);
        box.addEventListener('keydown', function(e) {
          if (e.key === 'Enter') { var f = items.find(function(it) { return it.style.display !== 'none'; }); if (f) f.click(); e.preventDefault(); }
        });
        list.__cselFilter = box;
      }
      if (head.firstChild) list.insertBefore(head, list.firstChild);
      show();
    }

    function openList() {   // never `open`: a page that loses it would call window.open
      closeAll(null);
      buildList();
      list.classList.add(OPEN_CLASS);
      fit();
    }

    function fit() {   // inside its scrolling panel: aligned to the right edge where it would stick out; scrolled up, never sideways
      list.style.left = list.style.right = '';
      var p = wrap.parentElement;
      while (p && p !== document.body && !/auto|scroll/.test(getComputedStyle(p).overflowY)) p = p.parentElement;
      var box = p && p !== document.body ? p.getBoundingClientRect() : {top: 0, right: window.innerWidth, bottom: window.innerHeight};
      if (list.getBoundingClientRect().right > box.right) { list.style.left = 'auto'; list.style.right = '0'; }
      var under = list.getBoundingClientRect().bottom - box.bottom;
      if (under > 0 && p && p !== document.body) p.scrollTop += Math.min(under, Math.max(0, wrap.getBoundingClientRect().top - box.top));
    }

    list.addEventListener('keydown', function(e) {
      var at = document.activeElement, shown = Array.prototype.filter.call(list.querySelectorAll('.__csel-item'), function(it) { return it.style.display !== 'none'; });
      var tabs = Array.prototype.slice.call(list.querySelectorAll('.__csel-tab')), t = tabs.indexOf(at), k = shown.indexOf(at);
      if (e.key === 'Escape') close();
      else if (t >= 0 && (e.key === 'ArrowRight' || e.key === 'ArrowLeft')) { var to = tabs[(t + (e.key === 'ArrowRight' ? 1 : tabs.length - 1)) % tabs.length]; to.click(); to.focus(); }
      else if ((e.key === 'Enter' || e.key === ' ') && (t >= 0 || k >= 0)) at.click();
      else if (e.key === 'ArrowDown' && shown.length) shown[Math.min(k + 1, shown.length - 1)].focus();
      else if (e.key === 'ArrowUp' && k >= 0) { var up = k ? shown[k - 1] : list.__cselFilter; if (up) up.focus(); }
      else if (e.keyCode === 9) { list.classList.remove(OPEN_CLASS); btn.focus(); return; }
      else return;
      e.preventDefault(); e.stopPropagation();
    });
    btn.addEventListener('keydown', function(e) {
      if (e.key !== 'Enter' && e.key !== ' ' && e.key !== 'ArrowDown') return;
      e.preventDefault(); e.stopPropagation();
      openList();
      var to = list.__cselFilter || list.querySelector('.__csel-item.__csel-sel:not([style*=none])') || list.querySelector('.__csel-item:not([style*=none])');
      if (to) to.focus();
    });

    btn.addEventListener('click', function(e) {
      e.preventDefault();   // inside a <label>, the click would otherwise activate the hidden native select and open its own list
      e.stopPropagation();
      if (list.classList.contains(OPEN_CLASS)) { closeAll(null); return; }
      openList();
      // no keyboard popping up over the list on touch screens
      if (list.__cselFilter && !window.matchMedia('(pointer: coarse)').matches) setTimeout(function() { list.__cselFilter.focus(); }, 0);
    });
    list.addEventListener('click', function(e) { e.preventDefault(); e.stopPropagation(); });

    // Catch every `.value = x` assignment anywhere in the page (this
    // codebase sets stats-tab defaults this way) without touching each
    // call site -- override the instance's own `value` accessor.
    Object.defineProperty(sel, 'value', {
      configurable: true,
      get: function() { return nativeValueDesc.get.call(sel); },
      set: function(v) { nativeValueDesc.set.call(sel, v); syncLabel(); },
    });

    syncLabel();
  }

  function enhanceAll(root) {
    (root || document).querySelectorAll('select').forEach(enhance);
  }

  document.addEventListener('click', function(e) {
    // Bug fix (2026-09-04, live user report -- "opacity by and basemap
    // dropdown boxes do not work, I click and nothing opens"): this
    // listener closes every open dropdown on ANY click outside it, but a
    // click on the toggle BUTTON itself was still reaching here and
    // immediately re-closing what that same click had just opened --
    // `e.stopPropagation()` inside the button's own handler didn't
    // reliably prevent it in every browser context this page runs in
    // (confirmed live via headless Chrome + a real DOM click: the class
    // was added, then removed again, all within the same synchronous
    // click). Checking the click's real target here, defensively, instead
    // of relying solely on propagation being stopped upstream.
    if (e.target && e.target.closest && e.target.closest('.__csel-wrap')) return;
    closeAll(null);
  });

  function boot() {
    enhanceAll(document);
    new MutationObserver(function(mutations) {
      mutations.forEach(function(m) {
        m.addedNodes && m.addedNodes.forEach(function(node) {
          if (node.nodeType !== 1) return;
          if (node.tagName === 'SELECT') enhance(node);
          else if (node.querySelectorAll) enhanceAll(node);
        });
      });
    }).observe(document.body, {childList: true, subtree: true});
  }
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', boot);
  } else {
    boot();
  }
})();
</script>
