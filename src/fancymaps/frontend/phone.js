/* Phone layout: windows as sheets (at the bottom, or at the side when the phone lies), buttons and inputs of touch size.
 * A page with its own phone layout sets window.__phoneLayout before the document is ready. */
(function (root) {
  'use strict';
  const F = root.FancyMaps, P = F.phone, doc = root.document;
  if (P.sheet) return;
  const CSS = `
.fm-grip{display:none}
.fm-phone .fm-grip{display:flex;align-items:center;position:sticky;top:0;z-index:3;height:36px;background:#fff;flex:none}
.fm-grip i{flex:1;align-self:stretch;margin-left:44px;cursor:pointer;touch-action:none;background:linear-gradient(#b9c0c8,#b9c0c8) center/44px 5px no-repeat}
.fm-grip button{width:44px;height:36px;border:0;background:none;font-size:24px;line-height:1;color:#444;cursor:pointer;padding:0}
.fm-phone .fm-btn{width:44px;height:44px;font-size:22px}
.fm-phone [data-role=button].fm-btn{bottom:calc(16px + env(safe-area-inset-bottom))!important}
.fm-phone .fm-btn[style*="left"]{left:16px!important}.fm-phone .fm-btn[style*="right"]{right:16px!important}
.fm-phone .fm-legend-box{top:16px;right:16px}
.fm-phone .fm-menu div{padding:10px 16px}
.fm-phone .fm-legend-box{max-height:35dvh;overflow:auto}
@media (max-width:430px){.fm-phone .fm-legend-box{top:70px}}
.fm-phone .fm-stats-window,.fm-phone .fm-controls-box{position:fixed;left:0;right:0;top:auto;bottom:0;z-index:1100;width:auto;min-width:0;max-width:none;min-height:0;height:56dvh;max-height:none;resize:none;border-radius:14px 14px 0 0;padding:0 12px calc(12px + env(safe-area-inset-bottom));overscroll-behavior:contain}
.fm-phone .fm-controls-box{height:auto;max-height:56dvh}
.fm-phone .fm-tall{height:90dvh;max-height:90dvh}
.fm-phone .fm-tab{min-height:40px;padding:6px 8px}
.fm-phone .fm-stats-window select,.fm-phone .fm-stats-window input:not([type=checkbox]):not([type=range]),.fm-phone .fm-controls-box select{font-size:16px;min-height:40px}
.fm-phone .fm-controls-box,.fm-phone .fm-controls-box label.fm-title{font-size:14px}
.fm-phone .fm-controls-box .fm-check{min-height:38px;margin:0}
.fm-phone .fm-panel input[type=range],.fm-phone #layer-switcher input[type=range]{min-height:32px}
.fm-phone .fm-panel input[type=checkbox],.fm-phone #layer-switcher input[type=checkbox],.fm-phone #layer-switcher input[type=radio]{width:20px;height:20px;vertical-align:middle}
.fm-phone .fm-menu{max-height:calc(100dvh - 80px)}
.fm-phone .maplibregl-ctrl-group button,.fm-phone .leaflet-bar .fm-bar-btn{width:44px;height:44px}
.fm-phone .maplibregl-ctrl-top-left .maplibregl-ctrl-zoom-in,.fm-phone .maplibregl-ctrl-top-left .maplibregl-ctrl-zoom-out{display:none}
.fm-phone .maplibregl-popup{max-width:calc(100vw - 24px)!important}
.fm-phone .maplibregl-popup-content{max-height:50dvh;overflow:auto;padding-top:34px}
.fm-phone .maplibregl-popup-close-button{width:36px;height:36px;font-size:22px}
.fm-phone #layer-switcher{width:min(280px,78vw);max-height:65dvh;font-size:14px}
.fm-phone #layer-switcher select{font-size:16px;min-height:38px}
.fm-phone #layer-switcher label{line-height:28px}
.fm-phone #layer-switcher-head button{width:40px;height:40px;font-size:18px;padding:0}
@media (orientation:landscape){
.fm-phone .fm-stats-window,.fm-phone .fm-controls-box{top:0;height:100dvh;max-height:100dvh;border-radius:0}
.fm-phone .fm-stats-window{right:auto;width:min(440px,55vw)}
.fm-phone .fm-controls-box{left:auto;width:min(320px,45vw)}
.fm-phone .fm-grip i{visibility:hidden}
}
`;
  /**
   * Gives a window its handle (taller, smaller, closed) and close button, seen only on a phone.
   * @param {HTMLElement} node
   * @param {function()} close
   */
  P.sheet = (node, close) => {
    const grip = F.util.el('div', { class: 'fm-grip' }, '<i></i><button type="button" title="' + F.t('popup.close') + '">×</button>');
    P.drag(grip.firstChild, (up) => {
      if (up === false && !node.classList.contains('fm-tall')) close();
      else node.classList.toggle('fm-tall', up);
    });
    grip.lastChild.addEventListener('click', close);
    node.prepend(grip);
  };
  /** The credits fold after a while, as the browser library does on the first drag. */
  const foldCredits = () => {
    for (const node of doc.querySelectorAll('.maplibregl-ctrl-attrib.maplibregl-compact-show')) {
      node.classList.remove('maplibregl-compact-show');
      node.removeAttribute('open');
    }
  };
  const start = () => {
    if (root.__phoneLayout) return;
    const style = doc.createElement('style');
    style.textContent = CSS;
    doc.head.appendChild(style);
    const follow = () => doc.documentElement.classList.toggle('fm-phone', P.is());
    follow();
    root.addEventListener('resize', follow);
    if (!P.is()) return;
    const legend = doc.getElementById('legend-slot');
    // the layer controls start folded; the legend stays when there is one
    if (root.__layerPanel && !doc.querySelector('#layer-switcher.legend-collapsed')) root.__layerPanel(legend && legend.children.length ? 'controls' : 'legend');
    setTimeout(foldCredits, 6000);
  };
  if (doc.readyState === 'loading') doc.addEventListener('DOMContentLoaded', start);
  else start();
})(window);
