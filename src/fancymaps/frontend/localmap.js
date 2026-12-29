/* The local effect map: points where a variable's effect is positive or negative, larger for a stronger one, with its legend. */
(function (root) {
  'use strict';
  const F = root.FancyMaps = root.FancyMaps || {};
  const L = F.localmap = F.localmap || {};
  const ID = 'fm-local', POS = '#2e8b57', NEG = '#c0392b';

  /** Removes the points and their legend. */
  L.clear = () => {
    const map = F.mainMap;
    if (map && map.getLayer && map.getLayer(ID)) { map.removeLayer(ID); map.removeSource(ID); }
    F.emit('legend', { key: ID, item: null });
  };
  /** Shows `variable.local_map` ({lon, lat, influence}) titled `title`. */
  L.show = (variable, title) => {
    L.clear();
    const map = F.mainMap, local = variable && variable.local_map;
    if (!map || !map.addSource || !local) return;
    const features = local.lon.map((lon, i) => ({ type: 'Feature', properties: { i: local.influence[i] }, geometry: { type: 'Point', coordinates: [lon, local.lat[i]] } }));
    map.addSource(ID, { type: 'geojson', data: { type: 'FeatureCollection', features } });
    map.addLayer({ id: ID, type: 'circle', source: ID, paint: {
      'circle-radius': ['interpolate', ['linear'], ['abs', ['get', 'i']], 0, 4, 1.5, 22],
      'circle-color': ['case', ['>=', ['get', 'i'], 0], POS, NEG], 'circle-opacity': 0.55, 'circle-stroke-width': 1, 'circle-stroke-color': '#fff' } });
    F.emit('legend', { key: ID, item: { type: 'categories', title, categories: [['+', POS], ['−', NEG]] } });
  };
})(typeof window !== 'undefined' ? window : globalThis);
