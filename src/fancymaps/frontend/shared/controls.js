/* Map controls: redraw, circle and opacity controls, shape and basemap switches (ids of the control panel). */
//__PART 0
function __redrawMatching(pred) {
  if (!window.__vgLayers) return;
  Object.keys(window.__vgLayers).forEach(function(k) {
    if (pred(k) && window.__vgLayers[k].redraw) window.__vgLayers[k].redraw();
  });
}
function __redrawAll() { __redrawMatching(function() { return true; }); }

//__PART 1
document.getElementById('circleFieldSelect').addEventListener('change', function(e) {
  window.__circleField = e.target.value;
  __updateCircleLegend(e.target.value);
  __redrawMatching(function(k) { return k.indexOf('circles:') === 0; });
});
__updateCircleLegend(window.__circleField);
// Bug fix (live user report, same root cause as the `__leafletMapRef` fix
// in `__updateCircleLegend` above): the ONLY place that re-called this
// function on zoom was inside `if (__leafletMap) {...}`, Folium-only --
// on MapLibre nothing ever refreshed the legend after the initial call
// above, so even with the correct per-resolution domain lookup it would
// stay frozen at whatever resolution was active on page load.
if (window.__mainMap && typeof window.__mainMap.on === 'function') {
  window.__mainMap.on('zoomend', function() { __updateCircleLegend(window.__circleField); });
}

document.getElementById('opacitySelect').addEventListener('change', function(e) {
  window.__opacityField = e.target.value;
  var legend = document.getElementById('opacityLegend');
  if (e.target.value === 'none') {
    legend.style.display = 'none';
  } else {
    legend.style.display = 'block';
    // Item 11: the dropdown's own <option> text already carries the field's
    // unit suffix (see `field_label`/`field_unit_suffix`) -- reuse it here
    // instead of the bare field name so the legend shows units too.
    var selOpt = e.target.options[e.target.selectedIndex];
    document.getElementById('opacityLegendField').textContent = selOpt ? selOpt.textContent : e.target.value;
    var d = __opacityFieldDomains[e.target.value];
    document.getElementById('opacityLegendMin').textContent = d ? __fmtLegendNum(d[0]) : '';
    document.getElementById('opacityLegendMax').textContent = d ? __fmtLegendNum(d[1]) : '';
  }
  __redrawAll();
});

document.getElementById('opacityContrastSlider').addEventListener('input', function(e) {
  var pct = parseInt(e.target.value, 10);
  window.__opacityContrast = pct / 100;
  document.getElementById('opacityContrastValue').textContent = pct + '%';
  if (window.__opacityField && window.__opacityField !== 'none') { __redrawAll(); }
});
document.getElementById('opacityContrastValue').textContent = '50%';

// Shared opacity slider for whichever shape (hexagons/circles/census) is
// currently active -- on top of, not instead of, the data-driven "Opacity
// by" field above (that one maps a field's value to opacity; this one is a
// simple global boost/fade).
document.getElementById('shapeOpacitySlider').addEventListener('input', function(e) {
  var pct = parseInt(e.target.value, 10);
  window.__shapeOpacity = pct / 100;
  // Remember this value against whichever shape is active, so switching
  // shapes and switching back restores what the user set, rather than
  // reverting to the type's original default.
  if (window.__shapeOpacityByType.hasOwnProperty(__activeShape)) {
    window.__shapeOpacityByType[__activeShape] = window.__shapeOpacity;
  }
  document.getElementById('shapeOpacityValue').textContent = pct + '%';
  __redrawMatching(function(k) { return k.indexOf('streets:') !== 0 && k.indexOf('development:') !== 0; });
});

// --- Shape dropdown (item F): hexagons/circles/census/none -----------------
var __shapeLayers = __PY_6__;
// Whichever shape `MultiHierarchyMap` was told to show by default (census
// where the study has census geometries, hexagons otherwise) -- this is the
// layer folium already attached, so the dropdown only has to AGREE with it,
// never swap anything at load time.
var __activeShape = __PY_7__;
document.getElementById('shapeSelect').value = __activeShape;
// Load the newly-active shape's own remembered/default opacity into the
// shared slider (issue 7: circles default to 80%, hexagons/census to 70%).
function __syncShapeOpacitySlider() {
  var op = window.__shapeOpacityByType.hasOwnProperty(__activeShape)
    ? window.__shapeOpacityByType[__activeShape] : 0.7;
  window.__shapeOpacity = op;
  var pct = Math.round(op * 100);
  var slider = document.getElementById('shapeOpacitySlider');
  if (slider) slider.value = pct;
  document.getElementById('shapeOpacityValue').textContent = pct + '%';
}
__syncShapeOpacitySlider();
document.getElementById('shapeSelect').addEventListener('change', function(e) {
  if (!__leafletMap) return;
  var oldVar = __shapeLayers[__activeShape];
  if (oldVar && window[oldVar]) __leafletMap.removeLayer(window[oldVar]);
  __activeShape = e.target.value;
  __syncShapeOpacitySlider();
  var newVar = __shapeLayers[__activeShape];
  if (__activeShape !== 'none' && newVar && window[newVar]) __leafletMap.addLayer(window[newVar]);
  // Explicit, not solely reliant on the `baselayerchange` event (which only
  // fires when a layer is actually added) -- selecting "none" adds nothing,
  // so the circle-field controls need to be hidden here directly too.
  var isCircles = __activeShape === 'circles';
  document.getElementById('circleFieldRow').style.display = isCircles ? 'block' : 'none';
  document.getElementById('circleLegend').style.display = isCircles ? 'block' : 'none';
  __redrawMatching(function(k) { return k.indexOf('streets:') !== 0 && k.indexOf('development:') !== 0; });
});

//__PART 2
// --- Scale bar ------------------------------------------------------------
// Bottom-left, where Leaflet's own control container keeps it flush to the
// corner. The stats button shares this corner but is offset upward
// (`bottom:56px`, see `_stats_panel_html`) so the two stack rather than
// overlap.
if (__leafletMap && L.control.scale) {
  L.control.scale({position: 'bottomleft', metric: true, imperial: true, maxWidth: 140}).addTo(__leafletMap);
}

// --- Settings panel toggle (mirrors #statsButton/#statsPanel) -------------
document.getElementById('mapSettingsButton').addEventListener('click', function() {
  var panel = document.getElementById('mapControls');
  panel.style.display = (panel.style.display === 'none') ? 'block' : 'none';
});

// --- Basemap opacity slider (item C) --------------------------------------
document.getElementById('basemapOpacitySlider').addEventListener('input', function(e) {
  if (!__leafletMap) return;
  var pct = parseInt(e.target.value, 10);
  document.getElementById('basemapOpacityValue').textContent = pct + '%';
  var op = pct / 100;
  // ONLY the dedicated `basemapPane` (the raster background tile layer) --
  // NOT Leaflet's default `tilePane`, which is where the hexagon/circle/
  // census/streets/development VectorGrid canvases render too (they don't
  // specify their own `pane` option), so setting opacity there faded
  // everything but the stops layer (which uses `markerPane`), a real bug.
  var basemapPane = __leafletMap.getPane('basemapPane');
  if (basemapPane) basemapPane.style.opacity = op;
});
document.getElementById('basemapOpacityValue').textContent = '60%';

// A persistent CSS rule (toggled via a class on the map container), not a
// one-off `img.style.filter` write to whatever tile <img> elements happen to
// exist at the moment the checkbox is clicked. The old approach reset to
// color on every zoom/pan: Leaflet's TileLayer creates brand-new <img>
// elements for every newly-visible tile coordinate as you zoom, and those
// never got the greyscale filter applied at all -- only the *already
// rendered* tiles at click-time did. A CSS class targets the selector
// itself, so it applies uniformly to every tile <img>, present or future,
// without any per-tile JS bookkeeping.
var __bwStyleTag = document.createElement('style');
__bwStyleTag.textContent =
  '.bw-basemap-active .leaflet-tile-pane img.leaflet-tile { filter: grayscale(100%); }';
document.head.appendChild(__bwStyleTag);
document.getElementById('bwCheckbox').addEventListener('change', function(e) {
  if (!__leafletMap) return;
  var container = __leafletMap.getContainer();
  container.classList.toggle('bw-basemap-active', e.target.checked);
});

// Background (raster basemap) tile layers always render in their own pane,
// pinned *below* Leaflet's default 'tilePane' (zIndex 200) where the
// VectorGrid hexagon/circle/census/streets/development canvases live.
// Without this, switching basemap appended the newly-added raster
// L.tileLayer after the already-attached vector canvases in the DOM (later
// DOM siblings paint on top within the same pane's stacking context), so it
// visually covered every shape layer until the user re-picked a shape and
// forced its canvas to re-attach on top again -- the exact "polygons/
// hexagons disappear until reselected" bug. A dedicated lower-zIndex pane
// makes the basemap render underneath regardless of add/DOM order, so this
// can never regress no matter what order layers get (re)added in.
if (__leafletMap && !__leafletMap.getPane('basemapPane')) {
  __leafletMap.createPane('basemapPane');
  __leafletMap.getPane('basemapPane').style.zIndex = 150;
}

var __backgroundLayers = {};
var __backgroundSpecs = __PY_10__;
var __activeBackground = __PY_11__;
var __defaultBasemapSwapped = false;
// Without WebGL / web workers (e.g. Colab's output frame) MapLibre draws no tiles: after a few seconds
// swap it for the same OpenFreeMap tiles drawn on canvas (Leaflet.VectorGrid).
function __watchVectorTiles(key, spec) {
  var gl = __backgroundLayers[key], loaded = false;
  try { gl.getMaplibreMap().on('sourcedata', function(e) { if (e.tile) loaded = true; }); } catch (e) {}
  setTimeout(function() {
    if (loaded || __backgroundLayers[key] !== gl) return;
    var show = __leafletMap.hasLayer(gl);
    if (show) __leafletMap.removeLayer(gl);
    function build() {
      fetch('https://tiles.openfreemap.org/planet').then(function(r) { return r.json(); }).then(function(tj) {
        var st = {water: {fill: true, fillColor: '#c8d6e5', fillOpacity: 1, stroke: false, weight: 0},
          landcover: {fill: true, fillColor: '#dfe6d8', fillOpacity: 0.7, stroke: false, weight: 0},
          park: {fill: true, fillColor: '#d5e3cf', fillOpacity: 0.8, stroke: false, weight: 0},
          building: {fill: true, fillColor: '#e2e2e2', fillOpacity: 0.8, stroke: false, weight: 0},
          waterway: {color: '#c8d6e5', weight: 1}, transportation: {color: '#ffffff', weight: 1.5, opacity: 1},
          boundary: {color: '#b8b8c8', weight: 1, dashArray: '4 3'}};
        var vg = L.vectorGrid.protobuf(tj.tiles[0], {
          vectorTileLayerStyles: new Proxy(st, {get: function(t, k) { return t[k] || []; }}),
          maxNativeZoom: 14, attribution: spec.attribution, pane: 'basemapPane'});
        __backgroundLayers[key] = vg;
        if (show && __activeBackground === key) vg.addTo(__leafletMap);
      });
    }
    if (window.L && L.vectorGrid) { build(); return; }
    var sc = document.createElement('script');
    sc.src = 'https://unpkg.com/leaflet.vectorgrid@1.3.0/dist/Leaflet.VectorGrid.bundled.min.js';
    sc.onload = build; document.head.appendChild(sc);
  }, 8000);
}
function __setBackground(key) {
  if (!__leafletMap) return;
  if (!__backgroundLayers[key]) {
    var spec = __backgroundSpecs[key];
    __backgroundLayers[key] = spec.style
      ? L.maplibreGL({style: spec.style, attribution: spec.attribution, pane: 'basemapPane'})
      : L.tileLayer(spec.url, {attribution: spec.attribution, maxZoom: 20, pane: 'basemapPane'});
    if (spec.style) { __watchVectorTiles(key, spec); }
  }
  if (__defaultBasemapSwapped && __backgroundLayers[__activeBackground]) {
    __leafletMap.removeLayer(__backgroundLayers[__activeBackground]);
  } else {
    // The initial basemap was created by folium/geohierarchy directly in
    // Leaflet's default 'tilePane', not our dedicated 'basemapPane' -- find
    // it via the map's own layer registry and remove it, whether this is the
    // first user-driven switch OR the one-time swap-in below (so the basemap
    // opacity slider works on the very first drag, not only after the user
    // has changed the background dropdown at least once).
    __leafletMap.eachLayer(function(layer) { if (layer instanceof L.TileLayer || (L.MaplibreGL && layer instanceof L.MaplibreGL)) __leafletMap.removeLayer(layer); });
    __defaultBasemapSwapped = true;
  }
  __backgroundLayers[key].addTo(__leafletMap);
  __activeBackground = key;
}
document.getElementById('backgroundSelect').addEventListener('change', function(e) { __setBackground(e.target.value); });
// Swap the folium-created default basemap into 'basemapPane' immediately on
// load (not lazily on first dropdown change) so the basemap-opacity slider
// (which only touches 'basemapPane') works right away.
__setBackground(__activeBackground);
// Apply the slider's own default (60%, issue 7) to the actual pane -- just
// setting the label text above doesn't touch the pane's real CSS opacity,
// which otherwise stays at the browser default (fully opaque) until the
// user first drags the slider.
(function() {
  var basemapPane = __leafletMap && __leafletMap.getPane('basemapPane');
  if (basemapPane) basemapPane.style.opacity = 0.6;
})();

__reorderLayers();
__makeStreetsClickThrough();
