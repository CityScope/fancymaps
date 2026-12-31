/* Texts by key from window.FM_TEXTS (fancymaps.i18n.script). FancyMaps.t(key, values); panels redraw on 'lang'. */
(function (root) {
  'use strict';
  const F = root.FancyMaps = root.FancyMaps || {};
  const data = () => root.FM_TEXTS || { langs: { en: 'English' }, texts: { en: {} } };
  let lang = 'en', store = 'fancymaps_lang', extra = {};
  const own = {};   // the page's own wording: {lang: {key: text}}

  /** The text of a key with its {name} places filled; the key itself when unknown (so data labels pass through). */
  F.t = (key, values) => {
    const tables = data().texts;
    let text = (extra[lang] || {})[key] || (own[lang] || {})[key] || (tables[lang] || {})[key] || (own.en || {})[key] || (tables.en || {})[key] || String(key);
    for (const name in values || {}) text = text.split('{' + name + '}').join(values[name]);
    return text;
  };
  const save = (code) => { try { root.localStorage.setItem(store, code); } catch (e) { /* private mode */ } };
  const choose = () => {
    const langs = data().langs;
    let saved = null;
    try { saved = root.localStorage.getItem(store); } catch (e) { /* private mode */ }
    if (saved && langs[saved]) return saved;
    for (const l of (root.navigator && root.navigator.languages) || []) {
      const code = l.toLowerCase().split('-')[0];
      if (langs[code]) return code;
    }
    return 'en';
  };
  const apply = (code) => {
    lang = code;
    if (root.document) root.document.documentElement.setAttribute('lang', code);
    F.emit('lang', code);
  };
  const set = (code) => {
    if (!data().langs[code]) return;
    save(code);
    apply(code);
  };
  /** A table given at run time (tests, checks). */
  const use = (code, table) => {
    extra = { [code]: table };
    apply(code);
  };
  /** Wording of this page, over the shared table. */
  const add = (tables) => { for (const code in tables) own[code] = Object.assign(own[code] || {}, tables[code]); };
  /** Every visible text and title of an element. */
  const shown = (node) => {
    const out = [];
    const walk = root.document.createTreeWalker(node, 4);
    for (let n = walk.nextNode(); n; n = walk.nextNode()) {
      if (!n.parentElement.closest('script,style,[translate=no]') && n.nodeValue.trim()) out.push(n.nodeValue.trim());
    }
    for (const e of node.querySelectorAll('[title],[placeholder],[aria-label]')) {
      for (const a of ['title', 'placeholder', 'aria-label']) if (e.getAttribute(a) && !e.closest('[translate=no]')) out.push(e.getAttribute(a));
    }
    return out;
  };
  /** The language button and its menu. */
  const button = () => {
    const langs = data().langs;
    if (Object.keys(langs).length < 2 || root.document.querySelector('[data-role="lang"]')) return;
    const menu = F.util.el('div', { class: 'fm-menu', translate: 'no', style: 'display:none' },
      Object.keys(langs).map((c) => '<div data-lang="' + c + '">' + F.util.esc(langs[c]) + '</div>').join(''));
    const btn = F.bar.add({ role: 'lang', title: langs[lang], emoji: '🌐', click: () => {
      const r = btn.getBoundingClientRect();
      const low = r.top > root.innerHeight / 2;   // a bar at the bottom opens its menu upwards
      menu.style.display = menu.style.display === 'none' ? 'block' : 'none';
      const z = menu.currentCSSZoom || 1;
      menu.style.left = r.left / z + 'px';
      menu.style.top = low ? 'auto' : (r.bottom + 6) / z + 'px';
      menu.style.bottom = low ? (root.innerHeight - r.top + 8) / z + 'px' : 'auto';
    } });
    btn.setAttribute('translate', 'no');
    menu.addEventListener('click', (e) => {
      const item = e.target.closest('[data-lang]');
      if (!item) return;
      set(item.dataset.lang);
      btn.title = langs[lang];
    });
    root.document.addEventListener('click', () => { menu.style.display = 'none'; });
    root.document.body.append(menu);
  };
  /** Picks the language (saved, else the browser's) and adds the button. */
  const init = (cfg) => {
    store = (cfg && cfg.key) || store;
    button();
    apply(choose());
  };
  F.i18n = { get lang() { return lang; }, t: F.t, set, use, add, init, shown };
})(typeof window !== 'undefined' ? window : globalThis);
