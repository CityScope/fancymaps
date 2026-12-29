    /* The tiles of a pmtiles file, quicker on a moving map. Every range of a file has an address of its own (a browser reads several ranges of one address one after another, each waiting for the
     * one before), is kept in memory, and at rest the tiles just outside the view are read, so a short move finds them here. */
    function fastTiles(protocol) {
      const kept = new Map(), LIMIT = 64e6; let held = 0;   // address and range -> {p: Promise, n: bytes}, the least recently used first
      function read(url, offset, length) {
        const k = url + '#' + offset + '-' + length, h = kept.get(k); if (h) { kept.delete(k); kept.set(k, h); return h.p; }
        const e = { n: 0 }; kept.set(k, e);
        e.p = fetch(url + (url.indexOf('?') < 0 ? '?' : '&') + 'r=' + offset + '-' + length, { headers: { range: 'bytes=' + offset + '-' + (offset + length - 1) } }).then((r) => {
          if (r.status !== 206 && r.status !== 200) throw new Error('tiles: ' + r.status + ' ' + url);
          return r.arrayBuffer();
        }).then((b) => {
          if (b.byteLength > length) b = b.slice(offset, offset + length);   // a server without ranges sends the whole file
          e.n = b.byteLength; held += e.n; for (const [q, x] of kept) { if (held <= LIMIT) break; if (!x.n || q === k) continue; kept.delete(q); held -= x.n; } return b;
        }).catch((x) => { kept.delete(k); throw x; });
        return e.p;
      }
      class Source { constructor(url) { this.url = url; } getKey() { return this.url; } async getBytes(offset, length) { return { data: (await read(this.url, offset, length)).slice(0) }; } }
      const file = (url) => { let f = protocol.get(url); if (!f) { f = new pmtiles.PMTiles(new Source(url)); protocol.add(f); } return f; };
      const of = (tileUrl) => { const m = /^pmtiles:\/\/(.+)\/\{z\}\/\{x\}\/\{y\}$/.exec(tileUrl || ''); return m && m[1]; };
      const tile = (params, abort) => { const m = /^pmtiles:\/\/(.+)\/\d+\/\d+\/\d+$/.exec(params.url), u = m ? m[1] : /^pmtiles:\/\/(.+)$/.exec(params.url)[1]; file(u); return protocol.tile(params, abort); };
      function around(map) {   // the ring of tiles around the view, of the sources on show
        const zm = map.getZoom(), b = map.getBounds(), use = new Set(), S = map.getStyle(), pad = 0.35;
        for (const l of S.layers) if (l.source && zm >= (l.minzoom || 0) && zm < (l.maxzoom || 24) && !(l.layout && l.layout.visibility === 'none')) use.add(l.source);
        for (const id of use) {
          const s = S.sources[id], u = s && s.type === 'vector' && s.tiles && of(s.tiles[0]); if (!u) continue; const z = Math.min(Math.floor(zm), s.maxzoom === undefined ? 22 : s.maxzoom); if (z < (s.minzoom || 0)) continue;
          const n = 2 ** z, X = (lng) => (lng + 180) / 360 * n, Y = (lat) => { const q = Math.sin(Math.max(-85, Math.min(85, lat)) * Math.PI / 180); return (0.5 - Math.log((1 + q) / (1 - q)) / (4 * Math.PI)) * n; };
          const w = X(b.getEast()) - X(b.getWest()), h = Y(b.getSouth()) - Y(b.getNorth()), B = s.bounds, lim = (v) => Math.max(0, Math.min(n - 1, Math.floor(v)));
          const x0 = lim(X(b.getWest()) - pad * w), x1 = lim(X(b.getEast()) + pad * w), y0 = lim(Y(b.getNorth()) - pad * h), y1 = lim(Y(b.getSouth()) + pad * h); if ((x1 - x0 + 1) * (y1 - y0 + 1) > 80) continue;
          for (let x = x0; x <= x1; x++) for (let y = y0; y <= y1; y++) {
            if (B && (x + 1 <= X(B[0]) || x > X(B[2]) || y + 1 <= Y(B[3]) || y > Y(B[1]))) continue;
            file(u).getZxy(z, x, y).catch(() => 0);
          }
        }
      }
      return { tile, watch: (map) => { let t = 0; map.on('idle', () => { clearTimeout(t); t = setTimeout(() => around(map), 150); }); map.on('movestart', () => clearTimeout(t)); } };
    }
