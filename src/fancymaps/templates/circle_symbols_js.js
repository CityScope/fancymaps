// Circle layers drawn from the polygon source: an SDF circle icon at each cell's centre, so no circle tile set exists.
// The page keeps talking about `circle-*` paint; this shim maps it onto the icon properties.
(function() {
  var PAINT = __PY_0__;   // layer id -> the original circle paint
  var ids = Object.keys(PAINT);
  if (!ids.length) return;
  var SET = {}; ids.forEach(function(i) { SET[i] = true; });
  var R = 28, orig = {};
  ids.forEach(function(i) { orig[i] = Object.assign({}, PAINT[i]); });
  var sdf = (function() {
    var c = document.createElement('canvas'); c.width = c.height = 64;
    var g = c.getContext('2d'); g.fillStyle = '#fff'; g.beginPath(); g.arc(32, 32, R, 0, 2 * Math.PI); g.fill();
    return g.getImageData(0, 0, 64, 64);
  })();
  function addImg() { if (!map.hasImage('__circle_sdf')) map.addImage('__circle_sdf', sdf, {sdf: true}); }
  map.on('styleimagemissing', function(e) { if (e.id === '__circle_sdf') addImg(); });
  // radius (px) -> icon-size: divide every output, keeping a zoom curve at the top level
  function size(e, top) {
    if (typeof e === 'number') return e / R;
    if (Array.isArray(e) && top && e[0] === 'interpolate' && Array.isArray(e[2]) && e[2][0] === 'zoom') {
      return e.map(function(x, k) { return k >= 4 && k % 2 === 0 ? size(x, false) : x; });
    }
    if (Array.isArray(e) && top && e[0] === 'step' && Array.isArray(e[1]) && e[1][0] === 'zoom') {
      return e.map(function(x, k) { return k >= 2 && k % 2 === 0 ? size(x, false) : x; });
    }
    return ['/', e, R];
  }
  var setP = map.setPaintProperty.bind(map), getP = map.getPaintProperty.bind(map);
  map.setPaintProperty = function(id, prop, val, opt) {
    if (SET[id] && String(prop).indexOf('circle-') === 0) {
      orig[id][prop] = val;
      if (prop === 'circle-radius') map.setLayoutProperty(id, 'icon-size', size(val, true));
      else if (prop === 'circle-color') setP(id, 'icon-color', val, opt);
      else if (prop === 'circle-opacity') setP(id, 'icon-opacity', val, opt);
      return map;
    }
    return setP(id, prop, val, opt);
  };
  map.getPaintProperty = function(id, prop) {
    if (SET[id] && String(prop).indexOf('circle-') === 0) return orig[id][prop];
    return getP(id, prop);
  };
  function init() {
    addImg();
    ids.forEach(function(i) {
      var p = orig[i];
      ['circle-radius', 'circle-color', 'circle-opacity'].forEach(function(k) { if (p[k] !== undefined) map.setPaintProperty(i, k, p[k]); });
    });
  }
  if (map.isStyleLoaded()) init(); else map.once('load', init);
})();
