/* What a panel can be compared with: another scope of the sample, another place or a scenario. A dataset is {label, column(name), weight(), rows(), ids(), results}. */
(function (root) {
  'use strict';
  const F = root.FancyMaps = root.FancyMaps || {};
  const C = F.compare = F.compare || {};
  const sources = new Map();   // key -> {label, load, data, loading}
  const SCOPES = { all: 'scope.all', view: 'scope.view', selection: 'scope.selection' };

  /**
   * Adds something to compare with.
   * @param {string} key
   * @param {{label: string, load: function(): (object|Promise<object>)}} spec load() gives {sample?: table of another place,
   *   columns?: {name: values} replacing columns of the page's sample (a scenario), results?: correlation results by target}.
   */
  C.register = (key, spec) => {
    sources.set(key, { ...spec, data: null, loading: false });
    F.emit('compare', key);
  };
  C.clear = () => sources.clear();
  /** [key, label] of everything offered. */
  C.options = () => [['', '–'], ...Object.entries(SCOPES).map(([k, v]) => [k, F.t(v)]), ...Array.from(sources, ([k, s]) => [k, F.t(s.label)])];

  /** The page's own sample as a dataset. */
  C.main = (scope) => ({
    key: scope || F.sample.scope(), label: F.t(SCOPES[scope || F.sample.scope()]), own: true,
    column: (name) => F.sample.column(name), weight: () => F.sample.weight(), rows: () => F.sample.rows(scope), ids: () => F.sample.ids(), results: null,
  });
  const dataset = (key, source, got) => {
    const other = got.sample ? F.sample.unpack(got.sample) : null, over = got.columns || {};
    const size = other ? other.n : F.sample.size(), made = {};
    const column = (name) => {
      if (over[name]) return over[name];
      if (F.sample.isComputed(name)) return made[name] || (made[name] = F.sample.derive(name, column, size));
      if (other) return other.columns[name] || null;
      return F.sample.column(name);
    };
    return {
      key, label: F.t(source.label), own: false, column, results: got.results || null,
      weight: () => (other ? other.columns[other.weightName] : F.sample.weight()),
      rows: () => (other ? Array.from({ length: size }, (_, i) => i) : F.sample.rows('all')),
      ids: () => (other ? other.ids : F.sample.ids()),
    };
  };
  /** The dataset of a key; null for none or while it loads ('compare' is emitted when it arrives). */
  C.get = (key) => {
    if (!key) return null;
    if (SCOPES[key]) return C.main(key);
    const source = sources.get(key);
    if (!source) return null;
    if (source.data) return dataset(key, source, source.data);
    if (!source.loading) {
      source.loading = true;
      const got = source.load();
      if (got && !got.then) { source.data = got; return dataset(key, source, got); }
      Promise.resolve(got).then((data) => { source.data = data; F.emit('compare', key); }).catch(() => { source.loading = false; });
    }
    return null;
  };
  /** The places of a payload: each with a `sample` or a `url` holding {sample, results}. */
  C.places = (places) => {
    for (const p of places || []) {
      C.register(p.key, { label: p.label, load: () => (p.url ? fetch(p.url).then((r) => r.json()) : { sample: p.sample, results: p.results }) });
    }
  };
})(typeof window !== 'undefined' ? window : globalThis);
