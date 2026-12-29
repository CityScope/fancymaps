/* The drawing map of fancymaps.aoi.AreaPicker (anywidget): MapLibre and draw tools; `features` is synced with Python. */
import maplibregl from 'https://esm.sh/maplibre-gl@4.7.1';
import MapboxDraw from 'https://esm.sh/@mapbox/mapbox-gl-draw@1.4.3';

const css = (href) => {
  const link = document.createElement('link');
  link.rel = 'stylesheet';
  link.href = href;
  return link;
};
const color = '#2a6fdb';
const styles = [
  { id: 'fill', type: 'fill', filter: ['==', '$type', 'Polygon'], paint: { 'fill-color': color, 'fill-opacity': 0.15 } },
  { id: 'line', type: 'line', filter: ['!=', '$type', 'Point'], paint: { 'line-color': color, 'line-width': 2.5 } },
  { id: 'vertex', type: 'circle', filter: ['==', '$type', 'Point'], paint: { 'circle-radius': 5, 'circle-color': '#fff', 'circle-stroke-color': color, 'circle-stroke-width': 2 } }
];

function render({ model, el }) {
  Object.assign(MapboxDraw.constants.classes, { CONTROL_BASE: 'maplibregl-ctrl', CONTROL_PREFIX: 'maplibregl-ctrl-', CONTROL_GROUP: 'maplibregl-ctrl-group' });
  const node = document.createElement('div');
  node.style.cssText = 'width:100%;height:460px';
  el.append(css('https://unpkg.com/maplibre-gl@4.7.1/dist/maplibre-gl.css'), css('https://unpkg.com/@mapbox/mapbox-gl-draw@1.4.3/dist/mapbox-gl-draw.css'), node);
  const map = new maplibregl.Map({ container: node, style: model.get('style'), center: model.get('center'), zoom: 11 });
  const draw = new MapboxDraw({ displayControlsDefault: false, controls: { polygon: true, trash: true }, styles });
  map.addControl(draw, 'top-left');
  const push = () => {
    model.set('features', draw.getAll().features.filter((f) => f.geometry.coordinates[0] && f.geometry.coordinates[0].length > 3));
    model.save_changes();
  };
  let fitted = false;
  const show = () => {
    const features = model.get('features');
    draw.set({ type: 'FeatureCollection', features });
    const points = features.flatMap((f) => (f.geometry.type === 'Polygon' ? f.geometry.coordinates[0] : f.geometry.coordinates.flatMap((p) => p[0])));
    if (!points.length) return;
    const bounds = points.reduce((b, p) => b.extend(p), new maplibregl.LngLatBounds(points[0], points[0]));
    map.fitBounds(bounds, { padding: 30, duration: 0 });
  };
  let watcher = null;
  map.on('load', () => {
    // the notebook lays the cell out after the map exists: follow the size of the box
    watcher = new ResizeObserver(() => {
      map.resize();
      if (watcher && node.clientWidth && !fitted) { show(); fitted = true; }
    });
    watcher.observe(node);
    show();
    for (const name of ['draw.create', 'draw.update', 'draw.delete']) map.on(name, push);
    model.on('change:shown', show);
  });
  return () => {
    if (watcher) watcher.disconnect();
    map.remove();
  };
}
export default { render };
