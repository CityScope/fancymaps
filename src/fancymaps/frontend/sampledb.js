/* SampleDB: the browser side of geohierarchy.maps.sampledb. Pieces (tile, block, column group) are fetched once, shared by every caller (stats panel, colouring...), kept under a byte budget. */
(function (root) {
  'use strict';
  function SampleDB(base, opt) {
    opt = opt || {};
    this.base = base.replace(/\/?$/, '/');
    this.fetch = opt.fetch || ((u) => root.fetch(u));
    this.budget = opt.budget || 256e6;          // bytes kept before the least recently used unpinned piece goes
    this.pieces = new Map();                      // key -> {cols, n, bytes, t, pins}
    this.pending = new Map();                     // key -> Promise (a piece being fetched is fetched once)
    this.limit = opt.limit || 8; this.active = 0; this.queue = []; this.requests = 0; this.bytes = 0; this.tick = 0; this.index = null; this.used = 0;
  }
  const CT = { uint64: BigUint64Array, float32: Float32Array, int32: Int32Array, uint16: Uint16Array, int8: Int8Array, uint8: Uint8Array, float64: Float64Array };
  const SZ = { uint64: 8, float32: 4, int32: 4, uint16: 2, int8: 1, uint8: 1, float64: 8 };
  const P = SampleDB.prototype;
  P.open = function () {
    return this.fetch(this.base + 'index.json').then((r) => r.json()).then((ix) => { this.index = ix; return ix; });
  };
  P.level = function (name) { return this.index.levels.find((l) => l.name === name); };
  // the pieces a view needs: tiles x blocks 0..block x groups, only those that exist
  const hexParent = (hex, res) => {   // the H3 parent of a cell id (hex string) at a coarser resolution
    let v = BigInt('0x' + hex); v = (v & ~(0xFn << 52n)) | (BigInt(res) << 52n) | ((1n << BigInt((15 - res) * 3)) - 1n); return v.toString(16);
  };
  P._pt = function (tiles, b) {   // the pieces of block b are cut in tiles of its own resolution: the view tiles' ancestors
    const r = this.index.tres && this.index.tres[b];
    if (r === undefined || r >= this.index.tile_res) return tiles;
    const out = new Set(); for (const t of tiles) out.add(hexParent(t, r)); return Array.from(out);
  };
  P.keys = function (tiles, block, groups) {
    const out = [];
    for (let b = 0; b <= block; b++) if (this.index.all[b]) for (const g of groups) out.push(['all', b, g]);   // coarse blocks: one piece for every tile
    const bundle = this.index.bundle && groups.every((g) => this.index.bundle.indexOf(g) >= 0);   // a tile's groups in one file: one request
    for (let b = 0; b <= block; b++) {
      if (this.index.all[b]) continue;
      for (const t of this._pt(tiles, b)) { const e = this.index.tiles[t]; if (!e || !e.n[b]) continue; if (bundle) out.push([t, b, '+']); else for (const g of groups) out.push([t, b, g]); }
    }
    return out;
  };
  P._decode = function (g, n, buf, b) {
    const cols = {}; let off = 0;
    for (const c of this.index.groups[g]) {
      if (c.level !== undefined && c.level < b) continue;   // not written for rows of this block
      const len = n * c.width, Ty = CT[c.dtype];
      cols[c.name] = new Ty(buf, off, len); off += len * SZ[c.dtype];
    }
    return cols;
  };
  P._slot = function (job) {   // at most `limit` fetches at once
    return new Promise((res, rej) => {
      const go = () => { this.active++; Promise.resolve().then(job).then(res, rej).finally(() => { this.active--; const nx = this.queue.shift(); if (nx) nx(); }); };
      if (this.active < this.limit) go(); else this.queue.push(go);
    });
  };
  P._loadBundle = function (t, b) {   // one file with every group of the tile's piece: decoded into the pieces of each group
    const key = t + '.' + b + '.+';
    if (this.pending.has(key)) return this.pending.get(key);
    const n = this.index.tiles[t].n[b], names = this.index.bundle;
    if (names.every((g) => this.pieces.has(t + '.' + b + '.' + g))) { const r = names.map((g) => this.pieces.get(t + '.' + b + '.' + g)); r.forEach((pc) => { pc.t = ++this.tick; }); return Promise.resolve(r); }
    this.requests++;
    const gz = !!this.index.gz;
    const p = this._slot(() => this.fetch(this.base + t + '.' + b + '.all' + (gz ? '.bin.gz' : '.bin'))).then((r) => (gz ? new Response(r.body.pipeThrough(new DecompressionStream('gzip'))).arrayBuffer() : r.arrayBuffer())).then((buf) => {
      this.bytes += buf.byteLength;
      let off = 0; const out = [];
      for (const g of names) {
        const cols = {}; let len = 0;
        for (const c of this.index.groups[g]) {
          if (c.level !== undefined && c.level < b) continue;
          const Ty = CT[c.dtype], cnt = n * c.width; cols[c.name] = new Ty(buf, off + len, cnt); len += cnt * SZ[c.dtype];
        }
        const pc = { cols, n, bytes: Math.round(buf.byteLength * len / Math.max(1, buf.byteLength)), t: ++this.tick, pins: 0 };
        this.pieces.set(t + '.' + b + '.' + g, pc); this.used += pc.bytes; out.push(pc); off += len;
      }
      this.pending.delete(key); this._evict();
      return out;
    });
    this.pending.set(key, p);
    return p;
  };
  P._load = function (t, b, g) {
    if (g === '+') return this._loadBundle(t, b);
    const key = t + '.' + b + '.' + g;
    const have = this.pieces.get(key);
    if (have) { have.t = ++this.tick; return Promise.resolve(have); }
    if (this.pending.has(key)) return this.pending.get(key);
    const n = t === 'all' ? this.index.all[b] : this.index.tiles[t].n[b];
    this.requests++;
    const gz = !!this.index.gz;
    const p = this._slot(() => this.fetch(this.base + key + (gz ? '.bin.gz' : '.bin'))).then((r) => (gz ? new Response(r.body.pipeThrough(new DecompressionStream('gzip'))).arrayBuffer() : r.arrayBuffer())).then((buf) => {
      this.bytes += buf.byteLength;
      const pc = { cols: this._decode(g, n, buf, b), n, bytes: buf.byteLength, t: ++this.tick, pins: 0 };
      this.pieces.set(key, pc); this.used += pc.bytes; this.pending.delete(key); this._evict();
      return pc;
    });
    this.pending.set(key, p);
    return p;
  };
  // loads what is missing and pins it for `owner` (a view releases its pins with release(owner))
  P.ensure = function (tiles, block, groups, owner) {
    const ks = this.keys(tiles, block, groups);
    return Promise.all(ks.map(([t, b, g]) => this._load(t, b, g).then((pc) => { for (const q of [].concat(pc)) (q.owners = q.owners || new Set()).add(owner || ''); return pc; }))).then(() => ks);
  };
  P.release = function (owner) { for (const pc of this.pieces.values()) if (pc.owners) pc.owners.delete(owner || ''); };
  P._evict = function () {
    if (this.used <= this.budget) return;
    const idle = [...this.pieces.entries()].filter(([, p]) => !p.owners || !p.owners.size).sort((a, b) => a[1].t - b[1].t);
    for (const [k, p] of idle) { if (this.used <= this.budget) break; this.pieces.delete(k); this.used -= p.bytes; }
  };
  // visits the loaded pieces of tiles x blocks 0..block: fn(piece-columns merged over groups, n)
  P.each = function (tiles, block, groups, fn, from) {
    from = from || 0;
    for (let b = from; b <= block; b++) {
      const n = this.index.all[b]; if (!n) continue;
      const cols = {}; let ok = true;
      for (const g of groups) { const pc = this.pieces.get('all.' + b + '.' + g); if (!pc) { ok = false; break; } Object.assign(cols, pc.cols); }
      if (ok) fn(cols, n, 'all', b);
    }
    for (let b = from; b <= block; b++) {
      if (this.index.all[b]) continue;
      for (const t of this._pt(tiles, b)) {
        const e = this.index.tiles[t]; if (!e || !e.n[b]) continue;
        const cols = {}; let ok = true;
        for (const g of groups) { const pc = this.pieces.get(t + '.' + b + '.' + g); if (!pc) { ok = false; break; } Object.assign(cols, pc.cols); }
        if (ok) fn(cols, e.n[b], t, b);
      }
    }
  };
  const above = (id, r) => (id & ~(0xFn << 52n)) | (BigInt(r) << 52n) | ((1n << BigInt((15 - r) * 3)) - 1n);   // the H3 parent of a cell id (BigInt)
  // the tiles a level needs so that every unit touching `tiles` is complete: the hexagons bigger than a tile and the polygons that cross tiles bring their other tiles
  P.tilesFor = function (name, tiles) {
    const l = this.level(name), T = this.index.tile_res, all = this.index.tiles; if (!l) return tiles;
    const out = new Set(tiles);
    const m = /^h3_(\d+)$/.exec(name);
    if (m && +m[1] < T) {
      const r = +m[1], up = new Set(tiles.map((t) => hexParent(t, r)));
      this._up = this._up || {}; const by = this._up[r] || (this._up[r] = Object.keys(all).filter((t) => all[t].c === undefined).map((t) => [t, hexParent(t, r)]));
      for (const [t, p] of by) if (up.has(p)) out.add(t);
    }
    for (const c of l.cross || []) if (c.some((t) => out.has(t) && tiles.indexOf(t) >= 0)) for (const t of c) out.add(t);
    return Array.from(out);
  };
  /* people-weighted means of the units of every level up to `block` over the loaded rows: values(cols, n, piece key) -> [array per value]; -> {level: Map(unit -> [sum of value 0, 1 ..., people])}.
   * Only complete units are given: those of the tiles read (`tiles` null: every tile). The unit of an H3 level is the parent's id, that of a polygon level its index. */
  P.means = function (tiles, block, groups, values, levels) {
    const L = this.index.levels.filter((l) => l.block <= block && (!levels || levels.indexOf(l.name) >= 0)).map((l) => { const m = /^h3_(\d+)$/.exec(l.name); return { l, res: m && l.implicit ? +m[1] : null, A: new Map() }; });
    const all = !tiles, use = tiles || Object.keys(this.index.tiles), T = this.index.tile_res, seen = all ? null : new Set(use.map((t) => BigInt('0x' + t)));
    this.each(use, block, groups, (c, n, t, b) => {
      const v = values(c, n, t + '.' + b), k = v.length; let ok = null;
      if (seen) { ok = new Uint8Array(n); let last = 0n, was = 0; for (let i = 0; i < n; i++) { const p = above(c.id[i], T); if (p !== last) { last = p; was = seen.has(p) ? 1 : 0; } ok[i] = was; } }
      for (const { l, res, A } of L) {
        const w = c['w_' + l.name]; if (!w) continue;
        const u = res === null ? c['u_' + l.name] : null; let last = null, a = null;
        for (let i = 0; i < n; i++) {
          const wi = w[i]; if (!(wi > 0) || (ok && !ok[i])) continue;
          const id = u ? u[i] : above(c.id[i], res);
          if (id !== last) { last = id; a = A.get(id); if (!a) { a = new Float64Array(k + 1); A.set(id, a); } }
          for (let j = 0; j < k; j++) a[j] += wi * v[j][i];
          a[k] += wi;
        }
      }
    });
    const out = {}; for (const { l, A } of L) out[l.name] = A;
    return out;
  };
  P.tilesIn = function (box) {   // tiles whose bounding box meets [w, s, e, n]
    const out = [];
    for (const [t, e] of Object.entries(this.index.tiles)) { if (e.c !== undefined) continue; const b = e.bbox; if (!b || (b[0] <= box[2] && b[2] >= box[0] && b[1] <= box[3] && b[3] >= box[1])) out.push(t); }
    return out;
  };
  P.loadLevel = function (name) {   // a big level's units, people and exact means (a file of its own), read once
    const l = this.byName[name]; if (!l || !l.lazy || l.loaded) return Promise.resolve(l);
    if (l._p) return l._p;
    const gz = !!this.index.gz;
    return (l._p = this._slot(() => this.fetch(this.base + 'lvl.' + name + '.json' + (gz ? '.gz' : ''))).then((r) => (gz ? new Response(r.body.pipeThrough(new DecompressionStream('gzip'))).json() : r.json())).then((o) => { Object.assign(l, o); l.loaded = true; return l; }));
  };
  P.unitIndex = function (name) {   // unit id -> index of a level, built once
    const l = this.byName[name]; if (!l.idx) { l.idx = new Map(); l.ids.forEach((h, i) => l.idx.set(h, i)); } return l.idx;
  };
  P.blockOf = function (level) { return this.level(level).block; };
  root.SampleDB = SampleDB;
  if (typeof module !== 'undefined') module.exports = SampleDB;
})(typeof window !== 'undefined' ? window : globalThis);
