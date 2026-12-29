"""The full values of a map's cells, readable one cell or one column at a time."""
from __future__ import annotations

import gzip
import json
from pathlib import Path
from typing import Any, Mapping, Optional, Sequence, Union

import numpy as np

from .nested import h3_parent
from .store import _short

JS = Path(__file__).resolve().parents[1] / "templates" / "cell_table.js"


def write(out_dir: Union[str, Path], ids: np.ndarray, columns: Mapping[str, np.ndarray], chunk_res: int, names: Optional[Mapping[str, Sequence]] = None, meta: Optional[dict] = None) -> dict:
    """Writes the table and returns its index.

    Args:
        out_dir: Folder of the files (made if missing; the ``.cells`` files in it are replaced).
        ids: H3 id of every cell (uint64), all of one resolution.
        columns: ``name -> number of every cell`` (NaN = missing).
        chunk_res: H3 resolution of the tiles (three coarser than the cells: up to 343 cells in a tile).
        names: ``name -> text of every cell`` (None = none), kept as positions in a list of the texts.
        meta: More entries of the index.
    """
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    for f in out.glob("*.cells"):
        f.unlink()
    ids = np.asarray(ids, np.uint64)
    cols, texts = {k: np.asarray(v, np.float64) for k, v in columns.items()}, {}
    for k, v in (names or {}).items():
        s = [None if x is None or x != x else str(x) for x in v]
        texts[k] = sorted({x for x in s if x is not None})
        at = {x: i for i, x in enumerate(texts[k])}
        cols[k] = np.array([np.nan if x is None else at[x] for x in s])
    vals = {k: (v if k in texts else np.where(np.isfinite(v), _short(np.nan_to_num(v)), np.nan)).astype(np.float32) for k, v in cols.items()}
    tile = h3_parent(ids, chunk_res)
    order = np.lexsort((ids, tile))
    cut = np.r_[0, np.flatnonzero(np.diff(tile[order].astype(np.int64))) + 1, len(order)] if len(order) else np.zeros(1, int)
    chunks = {}
    for a, b in zip(cut[:-1], cut[1:]):
        i = order[a:b]
        parts = [gzip.compress(ids[i].tobytes(), 9, mtime=0)] + [gzip.compress(v[i].tobytes(), 9, mtime=0) for v in vals.values()]
        start = np.cumsum([4 * (len(parts) + 1)] + [len(p) for p in parts]).astype(np.uint32)
        nm = format(int(tile[i[0]]), "x")
        (out / f"{nm}.cells").write_bytes(start.tobytes() + b"".join(parts))
        chunks[nm] = int(b - a)
    res = int((int(ids[0]) >> 52) & 15) if len(ids) else 0
    idx = {"fmt": 2, "res": res, "chunk_res": int(chunk_res), "cols": list(cols), "names": texts, "chunks": chunks, **(meta or {})}
    (out / "index.json").write_text(json.dumps(idx, separators=(",", ":")))
    return idx
