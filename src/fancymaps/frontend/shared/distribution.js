/* Functions of the panels shared by every map (globals: pages call them by these names). */
//__PART 0
// At most n bins of equal width with round edges, from the 2nd to the 98th percentile of the weight; the ends take what lies beyond.
function __quantileBins(score, pop, n, column) {
  var __ix = [], __n = 0;
  for (var __i = 0; __i < score.length; __i++) if (score[__i] != null && score[__i] === score[__i] && pop[__i] > 0) __ix.push(__i);
  __ix.sort(function(a, b) { return score[a] - score[b]; });
  var __cum = 0, __tot = 0, __lo = null, __hi = null; __ix.forEach(function(i) { __tot += pop[i]; });
  for (var __k = 0; __k < __ix.length; __k++) { __cum += pop[__ix[__k]]; if (__lo === null && __cum >= 0.02 * __tot) __lo = score[__ix[__k]]; if (__hi === null && __cum >= 0.98 * __tot) { __hi = score[__ix[__k]]; break; } }
  var __min = __ix.length ? score[__ix[0]] : 0, __max = __ix.length ? score[__ix[__ix.length - 1]] : 1;
  if (__lo === null || __hi === null || __hi <= __lo) { __lo = __min; __hi = __max; }
  var edges = __niceEdges(__lo, __hi, n), text = __sameUnit(edges, column); __n = edges.length - 1;
  var binOf = function(s) { var k = 0; while (k < __n - 1 && s >= edges[k + 1]) k++; return k; };
  var labels = text.slice(0, __n).map(function(t, k) {
    if (k === __n - 1 && __max > edges[__n]) return t + '+';
    return k === 0 && __min < edges[0] ? '<' + text[1] : t + '\u2013' + text[k + 1];
  });
  return {binOf: binOf, labels: labels, edges: edges};
}
//__PART 1
// Bars of the shares of each side per bin, highest first. o: {labels, sums, total, secSums, totalSec, colour(k), attr(k)}.
function __distBars(o) {
  var binLabels = o.labels, popSums = o.sums, totalPop = o.total, secSums = o.secSums, totalSec = o.totalSec, n = binLabels.length;
  var attr = o.attr || function() { return ''; };
  // The bars are shares of each area's own total, on one scale that ends at the longest bar.
  var share = function(sums, total, k) { return total > 0 ? 100 * sums[k] / total : 0; }, top = 1e-9;
  for (var m = 0; m < n; m++) top = Math.max(top, share(popSums, totalPop, m), secSums ? share(secSums, totalSec, m) : 0);
  var track = function(p, colour, h) { return '<div style="flex:1;background:#eef1f4;border-radius:4px;height:' + h + 'px;overflow:hidden;"><div style="background:' + colour + ';height:100%;border-radius:4px;width:' + (100 * p / top) + '%;"></div></div>'; };
  var html = '';
  for (var k = n - 1; k >= 0; k--) {
    var colour = o.colour(k), p = share(popSums, totalPop, k);
    if (!secSums) {
      html += '<div' + attr(k) + ' style="margin-bottom:13px;"><div style="display:flex;justify-content:space-between;gap:8px;font-size:12px;color:#444;margin-bottom:2px;"><span style="font-weight:600;">' + binLabels[k] + '</span><span style="white-space:nowrap;">' + __short(popSums[k], 2) + ' (' + __short(p, 2) + '%)</span></div>' + track(p, colour, 11) + '</div>';
      continue;
    }
    var row = function(i, q, n) { return '<div style="display:flex;align-items:center;gap:8px;margin-top:' + (i ? 2 : 0) + 'px;" title="' + __short(n) + '">' + track(q, __SIDES[i], 9) + '<span style="width:44px;text-align:right;font-size:12px;color:#333;font-variant-numeric:tabular-nums;">' + __short(q, 2) + '%</span></div>'; };
    html += '<div' + attr(k) + ' style="display:flex;align-items:center;gap:8px;margin-bottom:9px;"><span style="width:62px;flex:none;display:flex;align-items:center;gap:6px;font-size:12px;font-weight:600;color:#444;"><i style="width:5px;height:20px;border-radius:2px;background:' + colour + ';"></i>' + binLabels[k] + '</span><div style="flex:1;min-width:0;">' + row(0, p, popSums[k]) + row(1, share(secSums, totalSec, k), secSums[k]) + '</div></div>';
  }
  return html;
}
//__PART 2
// Total and level of the two sides, each in the colour of its bars.
function __sidesTable(sides, totals, levels, headTotal, headLevel) {
  var line = function(i, total, level) { return '<tr><td style="padding:2px 10px 2px 0;">' + __swatch(i, sides[i]) + '</td><td style="padding:2px 10px;text-align:right;">' + __short(total) + '</td><td style="padding:2px 0 2px 10px;text-align:right;"><b>' + __short(level) + '</b></td></tr>'; };
  return '<table style="width:100%;border-collapse:collapse;font-weight:400;font-variant-numeric:tabular-nums;"><tr style="color:#667;font-size:12px;"><td></td><td style="padding:0 10px;text-align:right;">' + headTotal + '</td><td style="text-align:right;">' + headLevel + '</td></tr>' + line(0, totals[0], levels[0]) + line(1, totals[1], levels[1]) + '</table>';
}
