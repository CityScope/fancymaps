/* Functions of the panels shared by every map (globals: pages call them by these names). */
//__PART 0
function __h3Resolution(h3Hex) {
  return Number((BigInt('0x' + h3Hex) >> 52n) & 0xFn);
}
function __h3ToParent(h3Hex, parentRes) {
  var v = BigInt('0x' + h3Hex);
  var childRes = Number((v >> 52n) & 0xFn);
  if (parentRes >= childRes) return h3Hex;
  v = v & ~(0xFn << 52n);
  v = v | (BigInt(parentRes) << 52n);
  for (var r = parentRes + 1; r <= childRes; r++) {
    v = v | (0x7n << BigInt(45 - 3 * r));
  }
  return v.toString(16);
}
