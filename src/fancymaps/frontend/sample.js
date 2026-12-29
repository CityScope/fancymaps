/* The sample of cells the panels compute on: loading packed columns, filtering by view or selection, and columns computed in the browser from sampled ones. */
(function (root) {
  'use strict';
  const F = root.FancyMaps = root.FancyMaps || {};
  const state = { n: 0, weight: null, weightName: '', columns: {}, lon: null, lat: null, ids: null, view: null, selection: null, scope: 'all' };
  const computed = new Map();   // name -> spec, in the order registered
  const S = F.sample = F.sample || {};

  const decode = (text) => {
    const raw = atob(text), bytes = new Uint8Array(raw.length);
    for (let i = 0; i < raw.length; i++) bytes[i] = raw.charCodeAt(i);
    return new Float32Array(bytes.buffer);
  };
  const column = (value) => (typeof value === 'string' ? decode(value) : Float64Array.from(value, (v) => (v == null ? NaN : v)));
  const changed = (why) => F.emit('sample', { why });

  /** A table of fancymaps.sampling.sample_table (base64 columns) or one of plain arrays, as arrays. */
  S.unpack = (table) => {
    const columns = {};
    for (const name in table.columns) columns[name] = column(table.columns[name]);
    const weight = columns[table.weight];
    return { columns, weightName: table.weight, weight, n: table.n != null ? table.n : weight.length, ids: table.ids || null,
      lon: table.lon != null ? column(table.lon) : null, lat: table.lat != null ? column(table.lat) : null };
  };
  /** A column with several values per row of the loaded store: {width, rows: [typed array]}. */
  S.wide = (name) => (state.wide || {})[name] || null;
  S.load = (table) => {
    state.wide = {};
    Object.assign(state, S.unpack(table));
    state.selection = null;
    computed.forEach((spec) => { spec.dirty = true; });
    changed('load');
    return S;
  };

  /**
   * Reads the rows of a tiled store (fancymaps.sampling.build) for some tiles and level. Each row stands for `w_<level>`.
   * @param {object} db a SampleDB after open()
   * @param {{level: string, tiles?: string[], groups?: string[], weight?: string}} opt
   */
  S.loadStore = async (db, opt) => {
    const tiles = db.tilesFor(opt.level, opt.tiles || Object.keys(db.index.tiles).filter((t) => db.index.tiles[t].c === undefined));
    const block = db.level(opt.level).block, groups = ['core', 'w', ...(opt.groups || [])];
    await db.ensure(tiles, block, groups, 'sample');
    const parts = {}, wide = {}, ids = [];
    db.each(tiles, block, groups, (cols, n) => {
      const w = cols['w_' + opt.level];
      for (let i = 0; i < n; i++) {
        if (!(w && w[i] > 0)) continue;
        ids.push(cols.id[i].toString(16));
        for (const name in cols) {
          const width = cols[name].length / n;
          if (name === 'id' || /^[uw]_/.test(name) || name === 'pop') continue;
          if (width !== 1) {
            (wide[name] = wide[name] || { width, rows: [] }).rows.push(cols[name].subarray(i * width, (i + 1) * width));
            continue;
          }
          (parts[name] = parts[name] || []).push(cols[name][i]);
        }
        (parts.__w = parts.__w || []).push(w[i]);
      }
    });
    const name = opt.weight || 'weight', columns = { [name]: parts.__w || [] };
    for (const k in parts) if (k !== '__w') columns[k] = parts[k];
    const loaded = S.load({ columns, weight: name, ids });
    state.wide = wide;
    return loaded;
  };

  /**
   * Adds a column computed from other columns.
   * @param {string} name
   * @param {{inputs: string[], compute: function(object, object, number): ArrayLike<number>, params?: object, label?: string}} spec
   *   compute(inputs by name, parameter values, rows); params: {key: {value, min, max, step, label}} or {key: value}.
   */
  S.register = (name, spec) => {
    const params = {};
    for (const k in spec.params || {}) {
      const p = spec.params[k];
      params[k] = p !== null && typeof p === 'object' ? { ...p } : { value: p };
    }
    computed.set(name, { ...spec, params, dirty: true, data: null });
    changed('register');
    return S;
  };
  S.computed = () => Array.from(computed, ([name, spec]) => ({ name, label: spec.label || name, params: spec.params }));
  const dependents = (name) => {
    const out = new Set([name]);
    for (const [other, spec] of computed) if ((spec.inputs || []).some((i) => out.has(i))) out.add(other);
    return out;
  };
  /** Changes a parameter: the column and those computed from it are computed again; emits 'params'. */
  S.setParam = (name, key, value) => {
    const spec = computed.get(name);
    if (!spec || !spec.params[key]) throw new Error('unknown parameter ' + name + '.' + key);
    spec.params[key].value = value;
    for (const n of dependents(name)) computed.get(n).dirty = true;
    F.emit('params', { name, key, value });
    changed('params');
  };
  /** A column by name: a computed one is computed when out of date. Null when unknown or an input is missing. */
  S.column = (name) => {
    const spec = computed.get(name);
    if (!spec) return state.columns[name] || null;
    if (!spec.dirty) return spec.data;
    const data = S.derive(name, S.column, state.n);
    if (!data) return null;
    spec.data = data;
    spec.dirty = false;
    return data;
  };
  S.isComputed = (name) => computed.has(name);
  /** A computed column on other data: `get(name)` gives its inputs. */
  S.derive = (name, get, n) => {
    const spec = computed.get(name), inputs = {}, values = {};
    for (const i of spec.inputs || []) {
      inputs[i] = get(i);
      if (!inputs[i]) return null;
    }
    for (const k in spec.params) values[k] = spec.params[k].value;
    return Float64Array.from(spec.compute(inputs, values, n));
  };
  S.names = () => Array.from(new Set([...Object.keys(state.columns), ...computed.keys()]));
  S.weight = () => state.weight;
  S.weightName = () => state.weightName;
  S.size = () => state.n;
  S.ids = () => state.ids;

  /** Rows shown: 'all', 'view' (inside [west, south, east, north]) or 'selection' (cell ids). */
  S.setView = (bounds) => { state.view = bounds; if (state.scope === 'view') changed('view'); };
  S.select = (ids) => { state.selection = ids ? new Set(ids) : null; F.emit('select', ids); changed('select'); };
  S.setScope = (scope) => { state.scope = scope; changed('scope'); };
  S.scope = () => state.scope;
  S.rows = (scope) => {
    const use = scope || state.scope, out = [];
    const b = state.view, sel = state.selection;
    for (let i = 0; i < state.n; i++) {
      if (use === 'view' && b && state.lon && !(state.lon[i] >= b[0] && state.lon[i] <= b[2] && state.lat[i] >= b[1] && state.lat[i] <= b[3])) continue;
      if (use === 'selection' && sel && state.ids && !sel.has(state.ids[i])) continue;
      out.push(i);
    }
    return out;
  };
  /** Keeps the view rows in step with a maplibre map and emits 'move'. */
  S.follow = (map) => {
    const update = () => {
      const b = map.getBounds();
      F.emit('move', map);
      S.setView([b.getWest(), b.getSouth(), b.getEast(), b.getNorth()]);
    };
    map.on('moveend', update);
    update();
  };
})(typeof window !== 'undefined' ? window : globalThis);
