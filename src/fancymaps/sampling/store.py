"""Writes a sample as tile pieces ``<tile>.<block>.<group>.bin`` plus ``index.json`` (read by ``sampledb.js``).

The names ``pop``, ``u_<level>`` and ``w_<level>`` are part of the format.
"""
from __future__ import annotations

import gzip as _gz
import json
from pathlib import Path
from typing import Callable, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np

from .nested import build_nested, h3_parent, min_rows


MIN_PIECE_ROWS = 1500   # fewer rows per piece than this: a block gets bigger tiles
LAZY_MIN = 2000   # levels with more units than this keep their ids / weights / exact means in a file of their own


def _short(x: np.ndarray) -> np.ndarray:
    """float32 with the last 13 bits of the fraction cut (4 significant digits): the pieces compress to about half.

    Args:
        x: Values.

    Returns:
        The rounded float32 values.
    """
    b = np.asarray(x, np.float32).view(np.uint32)
    return ((b + np.uint32(1 << 12)) & np.uint32(0xFFFFE000)).view(np.float32)


def _block_tiles(rid: np.ndarray, block: np.ndarray, blocks: int, tile_res: int) -> Tuple[np.ndarray, List[int]]:
    """The tile of every row; a block whose rows would make many tiny pieces uses bigger tiles (up to 3 resolutions coarser).

    Args:
        rid: H3 id of every row.
        block: Block of every row.
        blocks: Number of blocks.
        tile_res: H3 resolution of the view tiles.

    Returns:
        ``(tile of every row, tile resolution of every block)``.
    """
    tres: List[int] = []
    tile = h3_parent(rid, tile_res)
    for b in range(blocks):
        sel = block == b
        r = tile_res
        while r > tile_res - 3 and sel.any() and sel.sum() / max(len(np.unique(h3_parent(rid[sel], r))), 1) < MIN_PIECE_ROWS:
            r -= 1
        tres.append(int(r))
        if r < tile_res:
            tile[sel] = h3_parent(rid[sel], r)
    return tile, tres


def _groups(nested: Mapping, rows: np.ndarray, ids: np.ndarray, weight: np.ndarray, levels: Sequence[tuple], implicit: Sequence[str],
            extra_groups: Optional[Mapping]) -> Tuple[Dict[str, Dict[str, np.ndarray]], Dict[str, int]]:
    """The column groups of the chosen rows and, per column, the last block that needs it.

    Args:
        nested: Result of :func:`~.nested.build_nested`.
        rows: Chosen cells.
        ids: H3 id of every cell.
        weight: Weight of every cell.
        levels: ``(name, unit index of every cell)``.
        implicit: Levels whose unit follows from the cell id.
        extra_groups: ``{group: {column: array}}`` over all cells.

    Returns:
        ``(groups, level of each column that stops being written after a block)``.
    """
    names = list(nested["levels"])
    core = {"id": ids[rows].astype(np.uint64), "pop": _short(np.asarray(weight)[rows])}
    for nm, unit in levels:
        if nm not in implicit:
            core["u_" + nm] = np.asarray(unit)[rows].astype(np.int32)
    lev_of = {"u_" + nm: j for j, nm in enumerate(names) if nm not in implicit}
    lev_of.update({"w_" + nm: j for j, nm in enumerate(names)})   # a row first chosen at level b has no use of the levels before b
    groups = {"core": core, "w": {"w_" + nm: _short(nested["weights"][nm]) for nm in names}}
    for g, cols in (extra_groups or {}).items():
        groups[g] = {c: np.asarray(a)[rows] for c, a in cols.items()}
    return groups, lev_of


def _crossing_units(nested: Mapping, rows: np.ndarray, levels: Sequence[tuple], implicit: Sequence[str], fine: np.ndarray) -> Dict[str, dict]:
    """The units of the polygon levels that reach into several tiles: a view that touches one needs all of them.

    Args:
        nested: Result of :func:`~.nested.build_nested`.
        rows: Chosen cells.
        levels: ``(name, unit index of every cell)``.
        implicit: Levels whose unit follows from the cell id.
        fine: View tile of every row.

    Returns:
        ``{level: {unit: [tile, ...]}}``.
    """
    cross: Dict[str, dict] = {}
    for nm, unit in levels:
        if nm in implicit:
            continue
        on = np.asarray(nested["weights"][nm]) > 0
        pairs = np.unique(np.column_stack([np.asarray(unit)[rows][on].astype(np.uint64), fine[on]]), axis=0)
        n_of = np.bincount(pairs[:, 0].astype(np.int64)) if len(pairs) else np.zeros(0, int)
        far = pairs[n_of[pairs[:, 0].astype(np.int64)] > 1] if len(pairs) else pairs
        cross[nm] = {}
        for u, t in far:
            cross[nm].setdefault(str(int(u)), []).append(format(int(t), "x"))
    return cross


class _Writer:
    """Writes the pieces of the blocks to a folder."""

    def __init__(self, out: Path, groups: Mapping, lev_of: Mapping[str, int], gzip: bool) -> None:
        """Keeps what every piece needs: the folder, the column groups, the last block of each column and whether to compress."""
        self.out, self.groups, self.lev_of, self.gzip = out, groups, lev_of, gzip

    def _write(self, stem: str, buf: bytes) -> None:
        """Writes one file."""
        if self.gzip:
            (self.out / f"{stem}.bin.gz").write_bytes(_gz.compress(buf, 6, mtime=0))
        else:
            (self.out / f"{stem}.bin").write_bytes(buf)

    def put(self, name: str, blk: int, sel: np.ndarray, bundle: bool = False) -> None:
        """Writes the rows ``sel`` as the piece(s) of tile ``name``, block ``blk``."""
        bufs = {g: b"".join(np.ascontiguousarray(c[sel]).tobytes() for k, c in cols.items() if self.lev_of.get(k, blk) >= blk) for g, cols in self.groups.items()}
        if bundle:
            self._write(f"{name}.{blk}.all", b"".join(bufs.values()))
        else:
            for g, buf in bufs.items():
                self._write(f"{name}.{blk}.{g}", buf)


def _write_pieces(writer: _Writer, tile: np.ndarray, rid: np.ndarray, block: np.ndarray, blocks: int, tres: Sequence[int], tile_res: int,
                  whole_rows: int, bundle_tiles: bool) -> Tuple[Dict[str, dict], Dict[str, int]]:
    """Writes every piece; returns ``(tiles, rows of the whole-area blocks)`` for the index.

    Args:
        writer: Piece writer.
        tile: Tile of every row.
        rid: H3 id of every row.
        block: Block of every row.
        blocks: Number of blocks.
        tres: Tile resolution of every block.
        tile_res: H3 resolution of the view tiles.
        whole_rows: A block with at most this many rows is one file for the whole area.
        bundle_tiles: All groups of a tile's piece go into one file.

    Returns:
        ``(tiles, all)``.
    """
    order = np.lexsort((rid, block, tile))
    t_sorted, b_sorted = tile[order], block[order]
    nblock = np.bincount(block, minlength=blocks)
    whole = [int(b) for b in range(blocks) if 0 < nblock[b] <= whole_rows]
    tiles: Dict[str, dict] = {}
    allp: Dict[str, int] = {}
    keys = np.flatnonzero(np.r_[True, (t_sorted[1:] != t_sorted[:-1]) | (b_sorted[1:] != b_sorted[:-1]), True])
    for a, b in zip(keys[:-1], keys[1:]):
        sel = order[a:b]
        name, blk = format(int(t_sorted[a]), "x"), int(b_sorted[a])
        if blk not in whole:
            writer.put(name, blk, sel, bundle_tiles)
        t = tiles.setdefault(name, {"n": {}})
        if tres[blk] < tile_res:
            t["c"] = tres[blk]   # a coarse tile of the big-area blocks: not a view tile
        t["n"][str(blk)] = int(b - a)
    for blk in whole:
        sel = order[b_sorted == blk]
        writer.put("all", blk, sel)
        allp[str(blk)] = int(len(sel))
    for t in np.unique(h3_parent(rid, tile_res)):     # every tile a view can touch
        tiles.setdefault(format(int(t), "x"), {"n": {}})
    return tiles, allp


def _add_boxes(tiles: Dict[str, dict], ids: np.ndarray, weight: np.ndarray, lonlat: np.ndarray, tile_res: int) -> None:
    """Gives every tile the bounding box of all its weighted cells.

    Args:
        tiles: Tiles of the index, changed in place.
        ids: H3 id of every cell.
        weight: Weight of every cell.
        lonlat: ``(cells, 2)``.
        tile_res: H3 resolution of the view tiles.
    """
    live = np.asarray(weight) > 0
    ct, ll = h3_parent(np.asarray(ids)[live], tile_res), np.asarray(lonlat, np.float64)[live]
    o = np.argsort(ct, kind="stable")
    at = np.r_[0, np.flatnonzero(np.diff(ct[o])) + 1]
    lo, hi = np.minimum.reduceat(ll[o], at), np.maximum.reduceat(ll[o], at)
    for t, a, b in zip(ct[o][at], lo, hi):
        nm = format(int(t), "x")
        if nm in tiles:
            tiles[nm]["bbox"] = [round(float(x), 5) for x in (a[0], a[1], b[0], b[1])]


def _split_lazy_levels(idx: dict, out: Path, gzip: bool) -> None:
    """Moves the unit lists and exact means of the big levels to files of their own.

    Args:
        idx: The index, changed in place.
        out: Store folder.
        gzip: Whether the files are compressed.
    """
    for lv in idx["levels"]:
        if len(lv["ids"]) > LAZY_MIN:
            lv["hasExact"] = "exact" in lv
            body = json.dumps({k: lv.pop(k) for k in ("ids", "people", "exact", "cross") if k in lv}, separators=(",", ":")).encode()
            (out / (f"lvl.{lv['name']}.json" + (".gz" if gzip else ""))).write_bytes(_gz.compress(body, 6) if gzip else body)
            lv["lazy"] = True
            lv["n"] = 0


def write_store(out_dir, nested: Mapping[str, object], ids: np.ndarray, weight: np.ndarray, levels: Sequence[tuple], unit_ids: Mapping[str, Sequence],
                tile_res: int, extra_groups: Optional[Mapping[str, Mapping[str, np.ndarray]]] = None, level_extra: Optional[Mapping[str, dict]] = None,
                lonlat: Optional[np.ndarray] = None, meta: Optional[dict] = None, implicit: Sequence[str] = (), gzip: bool = False, whole_rows: int = 60000,
                bundle_tiles: bool = False) -> dict:
    """Writes the pieces and ``index.json`` of a nested sample.

    Args:
        out_dir: Folder of the store.
        nested: Result of :func:`~.nested.build_nested`.
        ids: H3 id of every cell.
        weight: Weight (people, area...) of every cell.
        levels: ``(name, unit index of every cell)`` as given to the sampler.
        unit_ids: Id of every unit per level.
        tile_res: H3 resolution of the view tiles.
        extra_groups: ``{group: {column: array (cells[, width])}}``.
        level_extra: More per-level data for the index.
        lonlat: ``(cells, 2)`` to give every tile a bounding box.
        meta: More keys of the index.
        implicit: Levels whose unit is a function of the cell id (H3 parents).
        gzip: Write ``.bin.gz``.
        whole_rows: A block with at most this many rows is written once for the whole area.
        bundle_tiles: The groups of a tile's piece go into one file.

    Returns:
        The index.
    """
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    rows, block = np.asarray(nested["row"]), np.asarray(nested["block"])
    names = list(nested["levels"])
    rid = ids[rows]
    tile, tres = _block_tiles(rid, block, len(names), tile_res)
    groups, lev_of = _groups(nested, rows, ids, weight, levels, implicit, extra_groups)
    cross = _crossing_units(nested, rows, levels, implicit, h3_parent(rid, tile_res))
    tiles, allp = _write_pieces(_Writer(out, groups, lev_of, gzip), tile, rid, block, len(names), tres, tile_res, whole_rows, bundle_tiles)
    if lonlat is not None:
        _add_boxes(tiles, ids, weight, lonlat, tile_res)
    specs = {g: [dict({"name": c, "dtype": str(a.dtype), "width": int(a.shape[1]) if a.ndim > 1 else 1}, **({"level": lev_of[c]} if c in lev_of else {}))
                 for c, a in cols.items()] for g, cols in groups.items()}
    idx = {"bundle": list(groups) if bundle_tiles else None, "all": allp, "gz": bool(gzip), "tile_res": int(tile_res), "tres": tres, "blocks": len(names),
           "tiles": tiles, "groups": specs,
           "levels": [dict({"name": nm, "block": j, "ids": list(unit_ids[nm]), "implicit": nm in implicit, "error": nested["error"][nm]},
                           **({"cross": list(cross[nm].values())} if cross.get(nm) else {}), **((level_extra or {}).get(nm) or {})) for j, nm in enumerate(names)]}
    idx.update(meta or {})
    _split_lazy_levels(idx, out, gzip)
    (out / "index.json").write_text(json.dumps(idx, separators=(",", ":")))
    return idx


def build(out_dir, ids: np.ndarray, weight: np.ndarray, key: np.ndarray, target: Optional[np.ndarray], levels: Sequence[tuple],
          unit_ids: Mapping[str, Sequence], scores: Mapping[str, np.ndarray], tile_res: int = 6, tol: float = 1.0, extra_groups: Optional[Mapping] = None,
          level_extra: Optional[Mapping] = None, lonlat: Optional[np.ndarray] = None, meta: Optional[dict] = None, implicit: Sequence[str] = (),
          gzip: bool = False, whole_rows: int = 60000, bundle_tiles: bool = False, rows: Callable[[int], int] = min_rows) -> dict:
    """Builds the nested sample of the ``levels`` (coarsest first) and writes it.

    Args:
        out_dir: Folder of the store.
        ids: H3 id of every cell.
        weight: Weight of every cell.
        key: Order of the cells (:func:`~.nested.rank_key`).
        target: Values to keep when ``scores`` is not given.
        levels: ``(name, unit index of every cell)``.
        unit_ids: Id of every unit per level.
        scores: ``name -> value of every cell`` whose unit means must be kept.
        tile_res: H3 resolution of the view tiles.
        tol: Largest allowed error of a unit's mean.
        extra_groups: See :func:`write_store`.
        level_extra: See :func:`write_store`.
        lonlat: See :func:`write_store`.
        meta: See :func:`write_store`.
        implicit: See :func:`write_store`.
        gzip: See :func:`write_store`.
        whole_rows: See :func:`write_store`.
        bundle_tiles: See :func:`write_store`.
        rows: Rows a unit gets at least, given its number of cells.

    Returns:
        The index.

    Raises:
        ValueError: A level has a unit above ``tol`` after refinement.
    """
    nested = build_nested(weight, key, target, levels, tol=tol, scores=scores, rows=rows)
    bad = {k: v for k, v in nested["error"].items() if v > tol + 1e-9}
    if bad:
        raise ValueError(f"sample error above {tol} points: {bad}")
    return write_store(out_dir, nested, ids, weight, levels, unit_ids, tile_res, extra_groups, level_extra, lonlat,
                       dict(meta or {}, error=nested["error"]), implicit, gzip, whole_rows, bundle_tiles)
