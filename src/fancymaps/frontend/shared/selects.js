/* No native dropdown with a mouse or keyboard: a <select> opens a list drawn in the page. Touch screens keep the native one. Safe to load twice. */
(function (root) {
  'use strict';
  const F = root.FancyMaps = root.FancyMaps || {}, doc = root.document;
  if (F.selects) return;
  const CSS = '.fm-sel-list{position:fixed;z-index:2147483647;box-sizing:border-box;overflow-y:auto;background:#fff;color:#1f2933;border:1px solid #bbb;border-radius:6px;box-shadow:0 3px 14px rgba(0,0,0,.25);font:13px/1.35 system-ui,sans-serif;text-align:left;padding:3px 0}' +
    '.fm-sel-list div{padding:4px 12px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;cursor:pointer}.fm-sel-list .fm-sel-group{font-weight:700;opacity:.7;cursor:default}.fm-sel-list .fm-sel-in{padding-left:22px}' +
    '.fm-sel-list [aria-selected=true]{font-weight:600;background:#eef2ff}.fm-sel-list .fm-sel-at{background:#d6e4ff}.fm-sel-list [aria-disabled=true]{opacity:.45;cursor:default}' +
    'html.mapdark .fm-sel-list{background:#262a32;color:#e6e6e6;border-color:#454b56}html.mapdark .fm-sel-list [aria-selected=true]{background:#333a48}html.mapdark .fm-sel-list .fm-sel-at{background:#3f4b66}';
  let sel = null, list = null, rows = [], at = -1, typed = '', timer = 0;
  const fold = (t) => String(t).normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().trim();
  const usable = (node) => node && node.tagName === 'SELECT' && !node.disabled && !node.multiple && node.size <= 1 && !root.matchMedia('(pointer: coarse)').matches;

  const close = () => {
    if (list) list.remove();
    sel = list = null; rows = []; at = -1; typed = '';
  };
  const mark = (k) => {
    if (rows[at]) rows[at].el.classList.remove('fm-sel-at');
    at = k;
    if (!rows[at]) return;
    rows[at].el.classList.add('fm-sel-at');
    rows[at].el.scrollIntoView({ block: 'nearest' });
  };
  const choose = (k) => {
    const node = sel, row = rows[k];
    if (!row) return;
    close();
    node.focus({ preventScroll: true });
    if (node.selectedIndex === row.index) return;
    node.selectedIndex = row.index;
    if (node.value === row.value) node.value = row.value;   // pages that follow the value property
    node.dispatchEvent(new Event('input', { bubbles: true }));
    node.dispatchEvent(new Event('change', { bubbles: true }));
  };
  const line = (text, classes) => {
    const el = doc.createElement('div');
    el.textContent = text;
    el.className = classes;
    list.appendChild(el);
    return el;
  };
  const place = () => {
    const box = sel.getBoundingClientRect(), W = doc.documentElement.clientWidth, H = doc.documentElement.clientHeight;
    const below = H - box.bottom - 8, above = box.top - 8, down = below >= Math.min(list.scrollHeight + 2, 320) || below >= above;
    list.style.minWidth = Math.min(box.width, W - 8) + 'px';
    list.style.maxWidth = (W - 8) + 'px';
    list.style.maxHeight = Math.max(60, Math.min(320, down ? below : above)) + 'px';
    list.style.left = Math.max(4, Math.min(box.left, W - list.offsetWidth - 4)) + 'px';
    list.style.top = Math.max(4, down ? box.bottom + 2 : box.top - list.offsetHeight - 2) + 'px';
  };
  const open = (node) => {
    close();
    sel = node;
    list = doc.createElement('div');
    list.className = 'fm-sel-list';
    list.setAttribute('role', 'listbox');
    let group = null;
    [...node.options].forEach((o, index) => {
      const parent = o.parentNode.tagName === 'OPTGROUP' ? o.parentNode : null;
      if (o.hidden || (parent && parent.hidden)) return;
      if (parent && parent !== group) line(parent.label, 'fm-sel-group');
      group = parent;
      const el = line(o.label, parent ? 'fm-sel-in' : ''), off = o.disabled || !!(parent && parent.disabled), k = rows.length;
      el.setAttribute('role', 'option');
      el.setAttribute('aria-selected', String(index === node.selectedIndex));
      if (off) { el.setAttribute('aria-disabled', 'true'); return; }
      rows.push({ el, index, value: o.value, text: fold(o.label) });
      el.addEventListener('mousemove', () => { if (at !== k) mark(k); });
      el.addEventListener('click', () => choose(k));
    });
    for (const type of ['mousedown', 'click']) list.addEventListener(type, (e) => { e.preventDefault(); e.stopPropagation(); });   // panels that close on outside clicks
    (doc.fullscreenElement || doc.body).appendChild(list);
    place();
    mark(Math.max(0, rows.findIndex((r) => r.index === node.selectedIndex)));
  };

  const find = (key) => {
    clearTimeout(timer);
    timer = setTimeout(() => { typed = ''; }, 800);
    typed += fold(key) || ' ';
    const from = typed.length > 1 ? Math.max(at, 0) : at + 1;
    const order = rows.map((r, i) => (from + i) % rows.length);
    const k = order.find((i) => rows[i].text.startsWith(typed)) ?? order.find((i) => rows[i].text.includes(typed));
    if (k !== undefined) mark(k);
  };
  const keys = (e) => {
    const opens = e.key === 'Enter' || e.key === ' ' || e.key === 'ArrowDown' || e.key === 'ArrowUp' || e.key === 'F4';
    if (!list) {
      if (!opens || e.ctrlKey || e.metaKey || !usable(e.target)) return;
      e.preventDefault(); e.stopPropagation();
      const own = e.target.closest('.__csel-wrap');   // a select that already has its own list
      if (own) own.querySelector('.__csel-btn').click(); else open(e.target);
      return;
    }
    if (e.keyCode === 9) { close(); return; }   // Tab
    const last = rows.length - 1;
    if (e.key === 'Escape') close();
    else if (e.key === 'Enter' || (e.key === ' ' && !typed)) choose(at);
    else if (e.key === 'ArrowDown') mark(Math.min(at + 1, last));
    else if (e.key === 'ArrowUp') mark(Math.max(at - 1, 0));
    else if (e.keyCode === 36) mark(0);   // Home
    else if (e.keyCode === 35) mark(last);   // End
    else if (e.key.length === 1 && !e.ctrlKey && !e.metaKey) find(e.key);
    else return;
    e.preventDefault(); e.stopPropagation();
  };
  const press = (e) => {
    if (list && list.contains(e.target)) return;
    const node = e.target;
    if (e.button !== 0 || !usable(node) || node.closest('.__csel-wrap')) { close(); return; }
    e.preventDefault();
    const again = node === sel;
    close();
    node.focus({ preventScroll: true });
    if (!again) open(node);
  };

  const style = doc.createElement('style');
  style.textContent = CSS;
  (doc.head || doc.documentElement).appendChild(style);
  doc.addEventListener('mousedown', press, true);
  doc.addEventListener('keydown', keys, true);
  doc.addEventListener('scroll', (e) => { if (list && e.target !== list) close(); }, true);
  root.addEventListener('resize', close);
  root.addEventListener('blur', close);
  F.selects = { close };
})(window);
