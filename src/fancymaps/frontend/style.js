/* The look of the panels (the one of the transit maps), added to the page once. */
(function () {
  'use strict';
  const CSS = `
.fm-btn{position:absolute;z-index:1000;background:#fff;width:34px;height:34px;border-radius:50%;box-shadow:0 1px 4px rgba(0,0,0,.3);display:flex;align-items:center;justify-content:center;font-size:18px;cursor:pointer;border:0;padding:0;transition:transform .12s,box-shadow .12s}
.fm-btn:hover{transform:scale(1.08);box-shadow:0 2px 8px rgba(0,0,0,.4)}
.fm-stats-window{opacity:.999;position:absolute;bottom:64px;left:20px;z-index:1000;background:#fff;width:600px;height:calc(100vh - 150px);min-width:360px;min-height:240px;max-width:95vw;max-height:95vh;overflow:auto;resize:both;border-radius:6px;box-shadow:0 1px 6px rgba(0,0,0,.35);font:12px sans-serif;padding:10px;box-sizing:border-box}
.fm-tabs{display:flex;gap:4px;margin-bottom:8px;flex-wrap:wrap}
.fm-tab{flex:1 1 auto;min-width:0;padding:7px 8px;border:1px solid #d5d9de;background:#f5f6f8;color:#333;border-radius:6px;cursor:pointer;font:500 12px sans-serif;box-shadow:0 1px 1px rgba(0,0,0,.06)}
.fm-tab:hover{background:#e9edf2}
.fm-tab.active{background:#3a6ea8;border-color:#3a6ea8;color:#fff;font-weight:600;box-shadow:0 1px 3px rgba(58,110,168,.45)}
.fm-row{display:flex;gap:6px;margin-bottom:6px;flex-wrap:wrap;align-items:flex-end}
.fm-row>label{flex:1;min-width:0;font:12px sans-serif}
.fm-stats-window select,.fm-stats-window input[type=search],.fm-stats-window input[type=number]{width:100%;box-sizing:border-box;padding:5px 6px;border:1px solid #d5d9de;border-radius:4px;background:#fff;font:12px sans-serif;color:#222}
.fm-summary{font-weight:600;margin-bottom:8px}
.fm-track{flex:1;background:#eef1f4;border-radius:4px;overflow:hidden}
.fm-fill{height:100%;border-radius:4px}
.fm-controls-box{position:absolute;bottom:64px;right:20px;z-index:1000;background:#fff;padding:8px 10px;border-radius:6px;box-shadow:0 1px 6px rgba(0,0,0,.35);font:11.5px sans-serif;width:230px;max-height:75vh;overflow-y:auto;box-sizing:border-box}
.fm-controls-box label.fm-title{display:block;font-weight:600;color:#444;margin-bottom:2px;font-size:11px}
.fm-controls-box select,.fm-controls-box input[type=range]{width:100%;padding:3px 5px;border:1px solid #d5d9de;border-radius:4px;background:#f9fafb;font:11.5px sans-serif;color:#222;box-sizing:border-box}
.fm-controls-box .fm-field{margin-bottom:5px}
.fm-controls-box .fm-check{display:flex;align-items:center;gap:5px;color:#333;cursor:pointer;margin-bottom:4px}
.fm-seg{display:flex;border:1px solid #d5d9de;border-radius:6px;overflow:hidden}
.fm-seg button{flex:1;border:0;border-left:1px solid #d5d9de;background:#f9fafb;color:#333;font:11.5px sans-serif;padding:5px 4px;cursor:pointer}
.fm-seg button:first-child{border-left:0}
.fm-seg button:hover{background:#e9edf2}
.fm-seg button[aria-pressed=true]{background:#3a6ea8;color:#fff;font-weight:600}
.fm-note{color:#555;line-height:1.4;margin-top:4px;white-space:pre-line}
.fm-controls-box .fm-divider{margin:6px 0;border-top:1px solid #e5e8eb}
.fm-legend-box{position:absolute;top:20px;right:20px;z-index:900;background:#fff;padding:5px 9px;border-radius:6px;box-shadow:0 1px 4px rgba(0,0,0,.3);font:11px sans-serif;width:min(172px,80vw);box-sizing:border-box}
.fm-legend-box h4{margin:0;font:600 11px sans-serif}
.fm-legend-box .fm-item+.fm-item{margin-top:5px}
.fm-legend-box .fm-item-layer{display:flex;align-items:center;gap:6px}
.fm-legend-box .fm-item-layer+.fm-item-layer{margin-top:2px}
.fm-swatch{flex:none;width:18px;display:flex;justify-content:center}
.fm-swatch i{display:block}
.fm-card{font:12.5px/1.35 system-ui,sans-serif;color:#1f2933;min-width:200px;max-width:300px}
.fm-card-head{display:flex;justify-content:space-between;gap:12px;align-items:baseline;border-bottom:1px solid #e3e6ea;padding-bottom:5px;margin-bottom:5px}
.fm-card-head b.fm-figure{font-size:20px}
.fm-card-row{display:flex;justify-content:space-between;gap:12px}
.fm-card-item{display:flex;justify-content:space-between;gap:8px;padding:3px 4px;border-radius:5px;cursor:pointer}
.fm-card-item:hover{background:#eef3fa}
.fm-info{width:14px;height:14px;border-radius:50%;border:1px solid #b8bec6;background:#fff;color:#667;font:italic 10px serif;line-height:12px;padding:0;cursor:pointer;vertical-align:middle}
.fm-menu{position:absolute;z-index:100000;background:#fff;border:1px solid #ccc;border-radius:6px;box-shadow:0 2px 8px rgba(0,0,0,.3);padding:4px 0;min-width:130px;max-height:70vh;overflow:auto;font:13px sans-serif}
.fm-menu div{padding:6px 12px;cursor:pointer}
.fm-menu div:hover{background:#eef3fa}
.fm-sheet{position:fixed;left:0;right:0;bottom:0;z-index:2000;background:#fff;border-radius:14px 14px 0 0;box-shadow:0 -2px 12px rgba(0,0,0,.3);padding:12px 14px;max-height:55vh;overflow:auto}
.fm-sheet .fm-card{max-width:none}
`;
  if (typeof document === 'undefined' || document.getElementById('fm-style')) return;
  const node = document.createElement('style');
  node.id = 'fm-style';
  node.textContent = CSS;
  document.head.appendChild(node);
})();
