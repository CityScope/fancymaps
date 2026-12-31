/* The card of a clicked thing: a header with the one figure that sums it up, what makes that figure, then what it is connected to. A popup on a computer, a bottom sheet on a phone. */
(function (root) {
  'use strict';
  const F = root.FancyMaps = root.FancyMaps || {};
  const P = F.popup = F.popup || {};
  let open = null;

  /**
   * The html of a card.
   * @param {{title: string, subtitle?: string, figure?: string|number, color?: string, rows?: Array<[string, string|number]>,
   *          items?: Array<{label: string, value?: string|number, id?: string}>, extra?: string}} spec `extra` is trusted html.
   */
  P.card = (spec) => {
    const esc = F.util.esc, show = (v) => esc(typeof v === 'number' ? F.util.num(v) : v);
    const figure = spec.figure == null ? '' : '<b class="fm-figure" style="color:' + (spec.color || '#1f2933') + '">' + show(spec.figure) + '</b>';
    return '<div class="fm-card"><div class="fm-card-head"><div><b>' + esc(spec.title) + '</b>' + (spec.subtitle ? '<div style="color:#667">' + esc(spec.subtitle) + '</div>' : '') + '</div>' + figure + '</div>' +
      (spec.rows || []).map(([k, v]) => '<div class="fm-card-row"><span>' + esc(k) + '</span><b>' + show(v) + '</b></div>').join('') +
      (spec.items || []).map((it, i) => '<div class="fm-card-item" data-item="' + i + '"><span>' + esc(it.label) + '</span>' + (it.value == null ? '' : '<b>' + show(it.value) + '</b>') + '</div>').join('') +
      (spec.extra || '') + '</div>';
  };
  P.close = () => {
    if (open) open.remove();
    open = null;
  };
  /** Shows a card at a place; `onItem(item)` is called when a connected thing is clicked. */
  P.show = (map, lngLat, spec, onItem) => {
    P.close();
    const node = F.util.el('div', {}, P.card(spec));
    node.addEventListener('click', (e) => {
      const hit = e.target.closest('[data-item]');
      if (hit && onItem) onItem(spec.items[+hit.dataset.item]);
    });
    if (F.phone.is() || !map || !window.maplibregl) {
      node.className = 'fm-sheet';
      const shut = F.util.el('button', { type: 'button', title: F.t('popup.close') }, '×');
      shut.style.cssText = 'position:absolute;top:4px;right:8px;border:0;background:none;font-size:22px;cursor:pointer';
      shut.addEventListener('click', P.close);
      node.appendChild(shut);
      document.body.appendChild(node);
      open = node;
    } else {
      open = new window.maplibregl.Popup({ maxWidth: '320px' }).setLngLat(lngLat).setDOMContent(node).addTo(map);
      if (P.kit) P.kit.draggable(open);
    }
    return node;
  };
  /** A click on the layers opens the card made by `make(feature)`. */
  P.attach = (map, layers, make, onItem) => {
    for (const id of layers) {
      map.on('click', id, (e) => {
        const spec = make(e.features[0]);
        if (spec) P.show(map, e.lngLat, spec, onItem);
        F.emit('select', e.features[0]);
      });
    }
  };
})(typeof window !== 'undefined' ? window : globalThis);
