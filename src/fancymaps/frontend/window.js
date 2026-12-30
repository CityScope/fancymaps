/* A floating window with a title and a close button, a sheet on a phone. Used by the chart, the section and the panels a page adds. */
(function (root) {
  'use strict';
  const F = root.FancyMaps = root.FancyMaps || {};
  if (F.window) return;
  const CSS = '.fm-window{position:fixed;z-index:1002;background:#fff;border-radius:8px;box-shadow:0 2px 10px rgba(0,0,0,.25);font:12px sans-serif;color:#222;' +
    'box-sizing:border-box;max-width:calc(100vw - 32px);max-height:calc(100dvh - 150px);overflow:auto}' +
    '.fm-window-head{display:flex;align-items:center;justify-content:space-between;gap:8px;padding:6px 6px 0 12px;font-weight:700}' +
    '.fm-window-head button{border:0;background:none;font-size:20px;line-height:1;cursor:pointer;color:inherit;padding:2px 6px}' +
    '.fm-window-body{padding:6px 12px 10px}.fm-window-body select,.fm-window-body input{font:inherit}' +
    '.fm-window[data-dock=left]{left:16px;top:16px;width:320px}.fm-window[data-dock=right]{right:16px;bottom:72px;width:380px}' +
    '.fm-window[data-dock=bottom]{left:50%;transform:translateX(-50%);bottom:72px;width:640px}' +
    '.fm-phone .fm-window{left:0;right:0;top:auto;bottom:0;transform:none;width:auto;max-width:none;max-height:56dvh;border-radius:14px 14px 0 0;z-index:1100}' +
    '.fm-phone .fm-window-head button{display:none}';
  const style = () => {
    if (document.getElementById('fm-window-style')) return;
    const node = document.createElement('style');
    node.id = 'fm-window-style';
    node.textContent = CSS;
    document.head.appendChild(node);
  };
  /**
   * Makes a window.
   * @param {{role: string, title?: string, dock?: 'left'|'right'|'bottom', content?: string|Element, onClose?: function()}} o `title` is a text key or text
   * @returns {{element: Element, body: Element, open: function(), close: function(), isOpen: function(): boolean, remove: function()}}
   */
  F.window = (o) => {
    style();
    const esc = F.util.esc, box = F.util.el('div', { class: 'fm-window', 'data-dock': o.dock || 'right', 'data-window': o.role });
    box.innerHTML = '<div class="fm-window-head"><span></span><button type="button">×</button></div><div class="fm-window-body"></div>';
    const title = box.querySelector('span'), body = box.lastChild, button = box.querySelector('button');
    const label = () => { title.textContent = F.t(o.title || ''); button.title = F.t('popup.close'); };
    label();
    F.on('lang', label);
    if (typeof o.content === 'string') body.innerHTML = o.content; else if (o.content) body.appendChild(o.content);
    box.style.display = 'none';
    document.body.appendChild(box);
    const api = {
      element: box, body,
      isOpen: () => box.style.display !== 'none',
      open: () => { box.style.display = 'block'; if (F.phone && F.phone.is()) F.emit('window', api); },
      close: () => { if (box.style.display === 'none') return; box.style.display = 'none'; if (o.onClose) o.onClose(); },
      remove: () => { api.close(); box.remove(); },
    };
    button.addEventListener('click', api.close);
    if (F.phone && F.phone.sheet) F.phone.sheet(box, api.close);
    F.on('window', (other) => { if (other !== api && F.phone.is()) api.close(); });
    return api;
  };
})(window);
