/* A ranked list, the same on every map: tied ranks, the rows in view and the search by name or rank. */
//__PART 0
// Calls put(row, rank) on a sorted list; rows that read the same share the rank.
function __rankNumbers(list, textOf, put) {
  var prev = null, rank = 0;
  list.forEach(function(r, i) { var v = textOf(r); if (v !== prev) { rank = i + 1; prev = v; } put(r, rank); });
}
// The html of the rows in view of a list of `count` rows, each `height` px tall, plus a margin.
function __rankRows(scrollTop, viewHeight, height, count, rowHtml) {
  var first = Math.max(0, Math.floor(scrollTop / height) - 4), last = Math.min(count, first + Math.ceil(viewHeight / height) + 9), out = '';
  for (var i = first; i < last; i++) out += rowHtml(i);
  return out;
}
// Positions (at most 10) of the rows whose label holds the text, or of the row with the rank typed; null for an empty text.
function __rankHits(text, count, label, rankOf, up) {
  var fold = function(t) { return String(t).normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase(); }, q = fold(text.trim());
  if (!q) return null;
  var hits = [], num = q.match(/^#?(\d+)\.?$/);
  if (num) {
    var at = 0;
    while (at < count && !(up ? rankOf(at) <= +num[1] : rankOf(at) >= +num[1])) at++;
    return count ? [Math.min(at, count - 1)] : [];
  }
  for (var i = 0; i < count && hits.length < 40; i++) { var p = fold(label(i)).indexOf(q); if (p >= 0) hits.push([p, i]); }
  hits.sort(function(a, b) { return a[0] - b[0] || a[1] - b[1]; });
  return hits.slice(0, 10).map(function(h) { return h[1]; });
}
