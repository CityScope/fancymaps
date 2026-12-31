//__PART 0
/* Panel text size: a slider under "Text and icon size" that zooms the boxes of the page (panels, graphs, popups, lists, tooltips) through --ui-k. No rule acts at 100 %. Safe to load twice.
 * Scripts that place a box from viewport pixels divide by its currentCSSZoom. */
(function (root) {
  'use strict';
  const F = root.FancyMaps = root.FancyMaps || {}, doc = root.document, STORE = 'fancymaps_ui_size';
  if (F.uiSize) return;
  const ON = 'html.fm-ui', PHONE = [ON + '.fm-phone', ON + '.ptlos-mobile'];
  const vw = (v, less) => 'calc(' + v + 'vw / var(--ui-k) - ' + (less || 0) + 'px)', vh = (v, less, unit) => 'calc(' + v + (unit || 'vh') + ' / var(--ui-k) - ' + (less || 0) + 'px)';
  const BOXES = ['#layer-switcher', '#statsPanel', '#top-center-bar', '#topBarAddressForm', '#downloadPanel', '#langMenu', '#colInfoPanel', '#clipText', '#scoreEditPanel', '#scoreEditTip', '#scoreCfg', '#route-toolbar',
    '#editorPanel', '#editSummaryBar', '#citySelectorBar', '#cityDropdown', '.maplibregl-popup-content', '.fm-stats-window', '.fm-controls-box', '.fm-legend-box', '.fm-menu', '.fm-sheet'];
  // an id twice outranks the pages' own rules
  const rule = (box, style, at) => (at || [ON]).map((h) => h + ' ' + (box[0] === '#' ? box + box : box)).join(',') + '{' + style.split(';').map((s) => s + '!important').join(';') + '}';
  const fit = (box, w, h, at) => rule(box, 'min-width:0;min-height:0;max-width:' + w + ';max-height:' + h, at);
  const CSS = ON + ' :is(' + BOXES.join(',') + '){zoom:var(--ui-k)}' + ON + ' :is(' + BOXES.join(',') + ') :is(' + BOXES.join(',') + '){zoom:1}' +
    fit('#layer-switcher', vw(100, 40), vh(100, 65)) + rule('#layer-switcher', 'overflow-y:auto') + fit('#statsPanel', vw(100, 40), vh(100, 84)) +
    rule('#top-center-bar', 'box-sizing:border-box;width:max-content;max-width:' + vw(100, 20)) + rule('#topBarAddressForm', 'max-width:' + vw(100, 90)) +
    fit('#colInfoPanel', 'min(290px,' + vw(100, 12) + ')', vh(100, 12)) + rule('#colInfoPanel', 'box-sizing:border-box;overflow:auto') + fit('#downloadPanel', vw(100, 24), vh(100, 90)) + rule('#downloadPanel', 'overflow:auto') + fit('#scoreEditPanel', vw(100, 20), vh(100, 70)) +
    fit('.fm-stats-window', vw(100, 40), vh(100, 80)) + rule('.fm-controls-box', 'max-height:' + vh(100, 80)) + rule('.fm-legend-box', 'overflow:auto;max-height:' + vh(100, 40)) +
    rule('#langMenu', 'overflow:auto;max-height:' + vh(100, 70)) + rule('.fm-menu', 'overflow:auto;max-height:' + vh(100, 80)) + rule('.maplibregl-popup-content', 'box-sizing:border-box;overflow:auto;max-width:' + vw(100, 24) + ';max-height:' + vh(100, 90)) +
    ON + ' .maplibregl-popup[style*="max-width: 240px"]{max-width:calc(240px * var(--ui-k))!important}' + rule('.mcx', 'max-height:min(' + vh(62) + ',560px)') + rule('.__csel-list', 'max-height:min(260px,' + vh(40) + ')') +
    // phones: the sheets keep the width of the screen
    rule('#topBarAddressForm', 'right:calc(8px / var(--ui-k));bottom:calc(68px / var(--ui-k));max-width:' + vw(100, 16), PHONE) +
    rule('.pnl .pnl-seg', 'grid-auto-flow:row;grid-template-columns:repeat(auto-fit,minmax(72px,1fr))', PHONE) +
    rule('#statsPanel', 'width:' + vw(100) + ';max-width:' + vw(100) + ';height:' + vh(56, 0, 'dvh') + ';max-height:' + vh(56, 0, 'dvh'), PHONE) +
    rule('#statsPanel.ptlos-tall', 'height:' + vh(90, 0, 'dvh') + ';max-height:' + vh(90, 0, 'dvh'), PHONE) + rule('#top-center-bar', 'width:auto', PHONE) +
    rule('#layer-switcher', 'max-height:' + vh(62, 0, 'dvh'), PHONE) + PHONE.map((h) => h + '.ptlos-layers #layer-switcher#layer-switcher').join(',') + '{width:' + vw(100) + '!important;max-width:' + vw(100) + '!important}' +
    rule('#downloadPanel', 'max-width:none;max-height:' + vh(70), PHONE) + rule('#scoreEditPanel', 'max-width:none;max-height:' + vh(100, 70), PHONE) +
    rule('.mc .maplibregl-popup-content', 'width:' + vw(100) + ';max-width:' + vw(100), [ON + '.ptlos-mobile']) + rule('.mcx', 'max-height:' + vh(52), [ON + '.ptlos-mobile']) +
    '@media (orientation:portrait){' + fit('.fm-stats-window', 'none', vh(56, 0, 'dvh'), [ON + '.fm-phone']) + fit('.fm-controls-box', 'none', vh(56, 0, 'dvh'), [ON + '.fm-phone']) + '}' +
    '@media (orientation:landscape){' + rule('.fm-stats-window', 'width:min(440px,' + vw(55) + ');height:' + vh(100, 0, 'dvh') + ';max-height:none', [ON + '.fm-phone']) +
    rule('.fm-controls-box', 'width:min(320px,' + vw(45) + ');max-height:' + vh(100, 0, 'dvh'), [ON + '.fm-phone']) + '}';
  /** Scales the boxes to `percent` of their size; 100 leaves the page as it is. */
  const set = (percent) => {
    const page = doc.documentElement, k = percent / 100;
    if (k !== 1 && !doc.getElementById('fm-uisize')) { const s = doc.createElement('style'); s.id = 'fm-uisize'; s.textContent = CSS; doc.head.appendChild(s); }
    page.classList.toggle('fm-ui', k !== 1);
    if (k === 1) page.style.removeProperty('--ui-k'); else page.style.setProperty('--ui-k', k);
  };
  const load = () => { try { return +root.localStorage.getItem(STORE) || 100; } catch (e) { return 100; } }, save = (v) => { try { root.localStorage.setItem(STORE, v); } catch (e) { /* no storage */ } };
  let tries = 0; const start = () => {
    const near = doc.getElementById('symbolSizeSlider'); if (!near) { if (tries++ < 260) setTimeout(start, 500); return; }
    if (doc.getElementById('uiSizeSlider')) return;
    const row = doc.createElement('label'); row.style.cssText = 'display:block;margin-top:6px';
    const name = F.t && root.FM_TEXTS ? F.t('panels.size') : 'Panel text size';
    row.innerHTML = '<span>' + name + '</span> <span id="uiSizeValue"></span><br><input type="range" id="uiSizeSlider" min="70" max="200" step="10" style="width:100%">'; (near.closest('label') || near).after(row);
    const input = row.querySelector('input'), show = () => { doc.getElementById('uiSizeValue').textContent = input.value + '%'; }; input.value = load(); show(); set(+input.value);
    // applied on release: the slider is inside a box it resizes
    input.addEventListener('input', show); input.addEventListener('change', () => { save(input.value); set(+input.value); });
  };
  F.uiSize = { set }; if (doc) start();
})(typeof window !== 'undefined' ? window : globalThis);
