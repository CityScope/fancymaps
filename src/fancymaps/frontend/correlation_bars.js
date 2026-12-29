/* Drawing of the correlation rows: bars by measure, their scale, coverage chips and the local effect. */
(function (root) {
  'use strict';
  const F = root.FancyMaps = root.FancyMaps || {};
  const B = F.corbars = F.corbars || {};
  const POS = '#2e8b57', NEG = '#c0392b';
  B.SIDES = root.__SIDES;
  const pct = (v) => (100 * v).toFixed(0) + '%';
  const track = (inner) => '<div style="background:#e8ecf1;border-radius:3px;height:12px;position:relative"><div style="position:absolute;left:50%;width:1px;height:12px;background:#888"></div>' + inner + '</div>';
  const text = (t) => '<div data-role="value" style="font-size:10px;color:#555">' + t + '</div>';

  /** A plain or controlled correlation: from the middle, green above zero, red below. */
  B.signed = (value, end, colour) => {
    if (!F.util.ok(value)) return text('–');
    const side = value >= 0 ? 'left:50%' : 'right:50%', width = 50 * Math.min(1, Math.abs(value) / end);
    const fill = '<div style="position:absolute;top:0;height:12px;border-radius:3px;' + side + ';background:' + (colour || (value >= 0 ? POS : NEG)) + ';width:' + width + '%"></div>';
    return '<div style="flex:1">' + track(fill) + text((value >= 0 ? '+' : '') + value.toFixed(2)) + '</div>';
  };
  /** A variable's bar in a held-out measure ('gain', 'influence' or 'local'), drawn by the shared function. */
  B.effect = (v, measure, end, colour, two) => __corBar(v, colour || (measure === 'gain' ? '#3366cc' : B.SIDES[0]), {
    measure, gmax: end, imax: end, two, r2: ' R²', times: 'x', to: F.t('cor.range', { lo: '', hi: '' }), share: pct, positive: (share) => F.t('cor.positive', { share }),
  });
  /** The sticky heading with the ends of the scale. */
  B.scale = (measure, end, title) => {
    const gain = measure === 'gain', unit = measure === 'influence' || measure === 'local' ? 'x' : '';
    const f = (v) => (gain ? (100 * v).toFixed(1) : v.toFixed(2)) + unit;
    const ends = gain ? ['0', '+' + f(end / 2), '+' + f(end)] : ['−' + f(end), '0', '+' + f(end)];
    return __corHead(F.t('cor.variable'), F.util.esc(title || ''), ends);
  };
  /** How much of the weight a variable can be read for. */
  B.chip = (v) => __coverChip(v, pct, () => F.t('cor.coverage'));
})(typeof window !== 'undefined' ? window : globalThis);
