/* Reads the packed layers of fancymaps.map.encode: gzip and base64 of columns and delta-coded integer coordinates. */
(function (root) {
  'use strict';
  const F = root.FancyMaps = root.FancyMaps || {};
  const SCALE = 1e6;

  /** @param {{packed: string}} data @returns {Promise<object>} the FeatureCollection */
  F.decode = async (data) => {
    const bytes = Uint8Array.from(atob(data.packed), (c) => c.charCodeAt(0));
    const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'));
    const body = JSON.parse(await new Response(stream).text());
    let x = 0, y = 0, at = 0;
    const vertex = () => {
      x += body.xy[2 * at]; y += body.xy[2 * at + 1];
      const p = [x / SCALE, y / SCALE];
      if (body.z) p.push(body.z[at]);
      at++;
      return p;
    };
    const build = (node) => {
      if (node == null) return vertex();
      if (typeof node === 'number') return Array.from({ length: node }, vertex);
      return node.map(build);
    };
    const names = Object.keys(body.cols);
    const features = body.shapes.map(([type, node], i) => {
      const properties = {};
      for (const n of names) properties[n] = body.cols[n][i];
      return { type: 'Feature', properties, geometry: { type, coordinates: build(node) } };
    });
    return { type: 'FeatureCollection', features };
  };
})(window);
