//__PART 0
// Short text of a number: at most `digits` significant figures (3), k from ten thousand on.
function __short(v, digits) {
  if (v == null || !isFinite(v)) return '\u2013';
  var x = +(+v).toPrecision(digits || 3), a = Math.abs(x), s = a >= 1e9 ? [1e9, 'G'] : a >= 1e6 ? [1e6, 'M'] : a >= 1e4 ? [1e3, 'k'] : [1, ''];
  return (+(x / s[0]).toPrecision(3)).toLocaleString('en-US', {maximumFractionDigits: 6}) + s[1];
}
// Smallest step of 1, 2 or 5 times a power of ten that cuts `span` in `n` parts or fewer.
function __niceStep(span, n) {
  var raw = span / n, mag = Math.pow(10, Math.floor(Math.log10(raw)));
  return [1, 2, 5, 10].map(function(m) { return +(m * mag).toPrecision(1); }).find(function(s) { return s >= raw * (1 - 1e-9); });
}
// Round numbers from min to max, about `n` of them.
function __niceTicks(min, max, n) {
  if (!(max > min)) return [min];
  var step = __niceStep(max - min, n), ticks = [];
  for (var k = Math.ceil(min / step - 1e-9); k <= max / step + 1e-9; k++) ticks.push(+(k * step).toPrecision(12));
  return ticks;
}
// The same for a logarithmic axis: logarithms of 1, 2 and 5 times powers of ten, thinned to about `n`.
function __logTicks(min, max, n) {
  var out = [], ten = Math.LN10;
  for (var p = Math.floor(min / ten); p <= Math.ceil(max / ten); p++) [1, 2, 5].forEach(function(m) { var t = Math.log(m) + p * ten; if (t >= min - 1e-9 && t <= max + 1e-9) out.push([t, m]); });
  var tens = out.filter(function(t) { return t[1] === 1; });
  return (out.length > 2 * n && tens.length > 1 ? tens : out).map(function(t) { return t[0]; });
}
// Round edges of at most `n` bins that hold lo to hi; none needs more than 3 significant figures.
function __niceEdges(lo, hi, n) {
  var top = Math.max(Math.abs(lo), Math.abs(hi)) || 1, step = Math.max(__niceStep(hi - lo || top / 10, n), Math.pow(10, Math.floor(Math.log10(top)) - 2)), a, b;
  for (;;) {
    a = Math.floor(lo / step + 1e-9); b = Math.max(a + 1, Math.ceil(hi / step - 1e-9));
    if (b - a <= n) break;
    step = __niceStep(step * 1.01, 1);
  }
  var edges = [];
  for (var k = a; k <= b; k++) edges.push(+(k * step).toPrecision(12));
  return edges;
}
// Texts of numbers in one unit (all in k, or none).
// With the column of the values, a page's window.__columnText(column, value) writes those it knows (units, currency).
function __sameUnit(values, column) {
  if (column && typeof window !== 'undefined' && window.__columnText && values.length && window.__columnText(column, values[0]) != null) return values.map(function(v) { return window.__columnText(column, v); });
  var top = Math.max.apply(null, values.map(Math.abs)), s = top >= 1e9 ? [1e9, 'G'] : top >= 1e6 ? [1e6, 'M'] : top >= 1e4 ? [1e3, 'k'] : [1, ''];
  return values.map(function(v) { return v === 0 ? '0' : (+(v / s[0]).toPrecision(3)).toLocaleString('en-US', {maximumFractionDigits: 6}) + s[1]; });
}
