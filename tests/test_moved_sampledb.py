"""Nested sample: error limit per level, no row in two blocks, no piece fetched twice by the browser code."""
import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

import fancymaps
from fancymaps import sampling as S


def _data(n=60000, seed=1):
    rng = np.random.default_rng(seed)
    lat, lon = 42.3 + rng.random(n) * 0.4, -71.3 + rng.random(n) * 0.5
    import h3
    ids = np.array([int(h3.latlng_to_cell(a, b, 11), 16) for a, b in zip(lat, lon)], np.uint64)
    ids, first = np.unique(ids, return_index=True)
    lat, lon = lat[first], lon[first]
    n = len(ids)
    x = (lon - lon.min()) / (np.ptp(lon))
    pop = rng.gamma(2, 20, n) * (0.2 + x)
    s1 = np.clip(100 * x ** 2 + rng.normal(0, 8, n), 0, 100)
    s2 = np.clip(0.7 * s1 + rng.normal(0, 12, n) + 10, 0, 100)
    return ids, pop, {"a": s1, "b": s2, "c": np.clip(s1 * 0.4, 0, 100)}, np.column_stack([lon, lat])


def _build(tmp, whole=60000, bundle=False):
    ids, pop, sc, ll = _data()
    key = S.rank_key(list(sc.values()))
    allsc = np.column_stack(list(sc.values()))
    target = (allsc - allsc.mean(0)) / allsc.std(0)
    levels, uids = [], {}
    for r in (3, 5, 7):
        p = S.h3_parent(ids, r)
        u, inv = np.unique(p, return_inverse=True)
        levels.append((f"h3_{r}", inv)); uids[f"h3_{r}"] = [format(int(v), "x") for v in u]
    idx = S.build(tmp, ids, pop, key, target, levels, uids, sc, tile_res=5, tol=1.0, lonlat=ll, implicit=(), whole_rows=whole, bundle_tiles=bundle)
    return ids, pop, sc, levels, idx


def _group(tmp, idx, t, b, n, g):
    """The bytes of a group of a piece (cut out of the tile's bundle when the tiles are bundled)."""
    if t == "all" or not idx.get("bundle"):
        return (tmp / f"{t}.{b}.{g}.bin").read_bytes()
    buf, off = (tmp / f"{t}.{b}.all.bin").read_bytes(), 0
    for gg in idx["bundle"]:
        size = sum(n * c["width"] * np.dtype(c["dtype"]).itemsize for c in idx["groups"][gg] if c.get("level", int(b)) >= int(b))
        if gg == g:
            return buf[off:off + size]
        off += size


def _pieces(idx):
    """(file stem, block, rows) of every stored piece."""
    for b, n in idx["all"].items():
        yield "all", b, n
    for t, e in idx["tiles"].items():
        for b, n in e["n"].items():
            if b not in idx["all"]:
                yield t, b, n


@pytest.mark.parametrize("whole,bundle", [(60000, False), (150, False), (150, True)])
def test_error_limit_and_no_duplicate_rows(tmp_path, whole, bundle):
    ids, pop, sc, levels, idx = _build(tmp_path, whole, bundle)
    assert all(l["error"] <= 1.0 for l in idx["levels"])
    # read the pieces back: every row once, per-level estimates within tolerance of all cells
    rows = {}
    core = idx["groups"]["core"]
    for t, b, n in _pieces(idx):
        got = np.frombuffer(_group(tmp_path, idx, t, b, n, "core"), np.uint64, n)
        for i in got.tolist():
            assert i not in rows, "row stored twice"
            rows[i] = int(b)
    pos = {int(v): i for i, v in enumerate(ids)}
    for j, (nm, unit) in enumerate(levels):
        use = np.array([pos[i] for i, b in rows.items() if b <= j])
        w = np.zeros(len(ids))
        wl = {}
        for t, b, n in _pieces(idx):
            if int(b) > j:
                continue
            cid = np.frombuffer(_group(tmp_path, idx, t, b, n, "core"), np.uint64, n)
            wb = _group(tmp_path, idx, t, b, n, "w")
            arr = np.frombuffer(wb, np.float32).reshape(len(idx["levels"]) - int(b), n)[j - int(b)]
            for c, v in zip(cid.tolist(), arr.tolist()):
                w[pos[c]] = v
        for name, s in sc.items():
            nu = unit.max() + 1
            full = np.bincount(unit, pop * s, nu) / np.bincount(unit, pop, nu)
            est = np.bincount(unit, w * s, nu) / np.maximum(np.bincount(unit, w, nu), 1e-9)
            assert np.abs(est - full).max() <= 1.0 + 1e-6, (nm, name)
        assert abs(w.sum() - pop.sum()) < 1e-3 * pop.sum()


@pytest.mark.parametrize("whole,bundle", [(60000, False), (150, False), (150, True)])
def test_browser_never_fetches_a_piece_twice(tmp_path, whole, bundle):
    if not shutil.which("node"):
        pytest.skip("node missing")
    _build(tmp_path, whole, bundle)
    js = Path(fancymaps.__file__).parent / "frontend" / "sampledb.js"
    script = f"""
const fs=require('fs'); const DB=require({json.dumps(str(js))}); const dir={json.dumps(str(tmp_path))}+'/';
const calls=[]; const f=(u)=>{{calls.push(u); const p=dir+u.split('/').pop(); const b=fs.readFileSync(p);
  return Promise.resolve({{json:()=>JSON.parse(b.toString()), arrayBuffer:()=>Promise.resolve(b.buffer.slice(b.byteOffset,b.byteOffset+b.length))}});}};
(async()=>{{
 const db=new DB('x/',{{fetch:f}}); const ix=await db.open(); const tiles=Object.keys(ix.tiles);
 await Promise.all([db.ensure(tiles,0,['core'],'stats'), db.ensure(tiles,0,['core'],'color')]);   // two callers at once
 await db.ensure(tiles,2,['core','w'],'color'); await db.ensure(tiles,1,['core'],'stats');       // later, overlapping
 const seen=new Set(); let dup=0; for(const u of calls){{ if(seen.has(u)) dup++; seen.add(u); }}
 let rows=0, ids=new Set(); db.each(tiles,2,['core'],(c,n)=>{{rows+=n; for(const i of c.id) ids.add(i);}});
 console.log(JSON.stringify({{dup, rows, uniq: ids.size, requests: db.requests}}));
}})();
"""
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout.strip().splitlines()[-1]
    r = json.loads(out)
    assert r["dup"] == 0 and r["rows"] == r["uniq"]
