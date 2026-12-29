"""CellTable: what is written is read back, by cell and by column, and a column costs a fraction of the file."""
import json
import shutil
import subprocess

import numpy as np
import pytest

from fancymaps.sampling import celltable

h3 = pytest.importorskip("h3")


def test_cell_and_column(tmp_path):
    if not shutil.which("node"):
        pytest.skip("node missing")
    cells = sorted(h3.grid_disk(h3.latlng_to_cell(42.36, -71.06, 9), 14))
    ids = np.array([int(c, 16) for c in cells], np.uint64)
    rng = np.random.default_rng(0)
    cols = {f"c{i}": rng.uniform(0, 1000, len(ids)) for i in range(60)}
    cols["c3"][::5] = np.nan
    kind = [None if i % 7 == 0 else f"zone {i % 3}" for i in range(len(ids))]
    celltable.write(tmp_path, ids, cols, 6, {"zone": kind})
    js = f"""
    const fs = require('fs'), T0 = require({json.dumps(str(celltable.JS))}); let whole = 0;
    const fetch_ = async (u, o) => {{ let b = fs.readFileSync(u), st = 200; const r = o && o.headers && o.headers.Range; if (r) {{ const [a, z] = r.slice(6).split('-').map(Number); b = b.subarray(a, z + 1); st = 206; }} else whole++;
      return {{ ok: true, status: st, json: async () => JSON.parse(b.toString()), arrayBuffer: async () => b.buffer.slice(b.byteOffset, b.byteOffset + b.length) }}; }};
    (async () => {{ const cells = {json.dumps(cells)}, T = new T0({json.dumps(str(tmp_path))}, {{ fetch: fetch_ }}); await T.load('c3', cells); const col = cells.map((c) => T.value('c3', c)), bytes = T.bytes;
      await T.load('c3', cells); const again = T.bytes; const row = await T.cell(cells[8]); console.log(JSON.stringify({{ col: col.map((v) => v === undefined ? null : v), bytes, again, row }})); }})();"""
    out = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout)
    want = cols["c3"]
    assert all((g is None) == bool(np.isnan(w)) and (g is None or abs(g - w) < 1e-3 * w + 1e-9) for g, w in zip(out["col"], want))
    assert out["again"] == out["bytes"] < 0.12 * sum(f.stat().st_size for f in tmp_path.glob("*.cells"))
    assert out["row"]["zone"] == kind[8] and abs(out["row"]["c1"] / cols["c1"][8] - 1) < 1e-3
