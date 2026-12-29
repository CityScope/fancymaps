/* CellTable: the browser side of geohierarchy.maps.celltable. One cell with every column, or one column of the cells in view; a section is fetched once.
 *
 *   const T = new CellTable('cells/');  await T.open()
 *   await T.cell(id)            -> {column: value} | null
 *   await T.nearest(lng, lat)   -> {cell, row} of the cell at a point, or of the nearest one within two rings | null          (needs h3)
 *   await T.load(column, ids)   reads the column for the tiles of the cells (of the table's resolution or finer ones);  T.value(column, id) -> value | undefined (at once, from what is loaded)
 */
(function (root) {
  'use strict';
  const parent = (hex, r) => { let v = BigInt('0x' + hex); v = (v & ~(0xFn << 52n)) | (BigInt(r) << 52n) | ((1n << BigInt((15 - r) * 3)) - 1n); return v.toString(16); };
  const resOf = (hex) => Number((BigInt('0x' + hex) >> 52n) & 15n);
  const unzip = (u8) => new Response(new Blob([u8]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();
  function CellTable(base, opt) {
    this.base = base.replace(/\/?$/, '/'); this.fetch = (opt && opt.fetch) || ((u, o) => root.fetch(u, o)); this.tiles = new Map(); this.max = (opt && opt.max) || 60; this.requests = 0; this.bytes = 0;
  }
  const P = CellTable.prototype;
  P.open = function () { return this._open || (this._open = this.fetch(this.base + 'index.json').then((r) => (r.ok ? r.json() : null)).then((ix) => { this.index = ix; return ix; }).catch(() => null)); };
  P._get = async function (T, a, b) {   // bytes a..b of a tile's file
    if (T.whole) return T.whole.subarray(a, b);
    this.requests++;
    const r = await this.fetch(this.base + T.name + '.cells', b === undefined ? {} : { headers: { Range: 'bytes=' + a + '-' + (b - 1) } }), u = new Uint8Array(await r.arrayBuffer()); this.bytes += u.length;
    if (r.status === 206) return u;
    T.whole = u; return b === undefined ? u : u.subarray(a, b);
  };
  P._tile = function (name, whole) {   // the header and the cell ids of a tile
    let T = this.tiles.get(name); if (T) { this.tiles.delete(name); this.tiles.set(name, T); return whole ? T.ready.then(() => this._all(T)) : T.ready; }
    T = { name, n: this.index.chunks[name], cols: new Map() }; this.tiles.set(name, T);
    if (this.tiles.size > this.max) this.tiles.delete(this.tiles.keys().next().value);
    const head = 4 * (this.index.cols.length + 2);
    T.ready = (async () => {
      let u = whole ? await this._get(T) : await this._get(T, 0, head + 8 * T.n + 64);   // the ids compress: they end within these bytes
      T.at = new Uint32Array(u.slice(0, head).buffer);
      const ids = new BigUint64Array(await unzip(u.subarray(T.at[0], T.at[1]))); T.row = new Map(); T.ids = Array.from(ids, (v) => v.toString(16)); T.ids.forEach((h, i) => T.row.set(h, i));
      return T;
    })().catch(() => { this.tiles.delete(name); return null; });
    return T.ready;
  };
  P._all = async function (T) { if (T && !T.whole) await this._get(T); return T; };
  P._col = function (T, name) {
    if (!T) return Promise.resolve(null);
    if (T.cols.has(name)) return T.cols.get(name).p;
    const j = this.index.cols.indexOf(name); if (j < 0) return Promise.resolve(null);
    const e = {}; T.cols.set(name, e);
    return (e.p = this._get(T, T.at[j + 1], T.at[j + 2]).then(unzip).then((b) => (e.v = new Float32Array(b))).catch(() => { T.cols.delete(name); return null; }));
  };
  P._read = function (name, v) { const N = this.index.names && this.index.names[name]; return v !== v || v === undefined ? null : N ? N[v] : v; };
  P.cell = async function (id) {
    if (!(await this.open())) return null;
    const t = parent(id, this.index.chunk_res); if (!(t in this.index.chunks)) return null;
    const T = await this._tile(t, true), i = T && T.row.get(id); if (i === undefined || i === null) return null;
    const vs = await Promise.all(this.index.cols.map((c) => this._col(T, c))), out = {};
    this.index.cols.forEach((c, j) => { out[c] = vs[j] ? this._read(c, vs[j][i]) : null; }); return out;
  };
  P.nearest = async function (lng, lat) {
    if (!(await this.open()) || !root.h3) return null;
    const h3 = root.h3, c0 = h3.latLngToCell(lat, lng, this.index.res), k = Math.cos(lat * Math.PI / 180);
    const near = h3.gridDisk(c0, 2).map((c) => { const p = h3.cellToLatLng(c); return [c === c0 ? -1 : (p[0] - lat) ** 2 + ((p[1] - lng) * k) ** 2, c]; }).sort((a, b) => a[0] - b[0]);
    for (const [, c] of near) {
      const t = parent(c, this.index.chunk_res); if (!(t in this.index.chunks)) continue;
      const T = await this._tile(t); if (T && T.row.has(c)) return { cell: c, row: await this.cell(c) };
    }
    return null;
  };
  P.load = async function (name, ids) {
    if (!(await this.open())) return false;
    const R = this.index.chunk_res, want = new Set(); for (const id of ids) if (resOf(id) >= R) want.add(parent(id, R));
    await Promise.all(Array.from(want).filter((t) => t in this.index.chunks).map((t) => this._tile(t).then((T) => this._col(T, name)))); return true;
  };
  P.value = function (name, id) {
    const ix = this.index; if (!ix) return undefined;
    const r = resOf(id), T = r < ix.chunk_res ? null : this.tiles.get(parent(id, ix.chunk_res)), e = T && T.cols.get(name); if (!e || !e.v) return undefined;
    if (r >= ix.res) { const i = T.row.get(r > ix.res ? parent(id, ix.res) : id); return i === undefined ? undefined : this._read(name, e.v[i]); }
    let s = 0, n = 0; T.ids.forEach((h, i) => { if (parent(h, r) === id && e.v[i] === e.v[i]) { s += e.v[i]; n++; } }); return n ? s / n : undefined;   // a bigger cell: the mean of its cells
  };
  root.CellTable = CellTable;
  if (typeof module !== 'undefined') module.exports = CellTable;
})(typeof window !== 'undefined' ? window : globalThis);
