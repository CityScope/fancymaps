"""One PMTiles archive from the archives of the units of a level, keeping only the properties the page reads.

Features are not decoded: their geometry and id bytes are copied, only the key and value tables of each tile are rewritten.
"""
from __future__ import annotations

import gzip
import json
import shutil
import struct
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Callable, Collection, Iterator, Optional, Sequence, Union

from pmtiles.reader import MmapSource, Reader, all_tiles
from pmtiles.tile import Compression, TileType, zxy_to_tileid
from pmtiles.writer import Writer

BATCH = 64  # tiles per task


def _varint(buf: bytes, i: int) -> tuple[int, int]:
    value = shift = 0
    while True:
        b = buf[i]
        i += 1
        value |= (b & 0x7F) << shift
        if b < 0x80:
            return value, i
        shift += 7


def _encode(n: int) -> bytes:
    out = bytearray()
    while n > 0x7F:
        out.append(n & 0x7F | 0x80)
        n >>= 7
    out.append(n)
    return bytes(out)


def _fields(buf: bytes) -> Iterator[tuple[int, int, Union[int, bytes], bytes]]:
    """``(number, wire type, value, raw bytes)`` of every field of a protobuf message."""
    i = 0
    while i < len(buf):
        start = i
        tag, i = _varint(buf, i)
        wire = tag & 7
        if wire == 0:
            value, i = _varint(buf, i)
        else:
            n, i = _varint(buf, i) if wire == 2 else (8 if wire == 1 else 4, i)
            value, i = buf[i:i + n], i + n
        yield tag >> 3, wire, value, buf[start:i]


def _message(number: int, data: bytes) -> bytes:
    return _encode(number << 3 | 2) + _encode(len(data)) + data


def _short(value: bytes, figures: Optional[int]) -> bytes:
    """A fractional number with fewer figures, as a float; any other value as it is."""
    if figures is None or value[:1] not in (b"\x15", b"\x19"):   # float, double
        return value
    x = struct.unpack("<f" if value[0] == 0x15 else "<d", value[1:])[0]
    if x != x or x in (float("inf"), float("-inf")) or x == int(x):
        return value
    return b"\x15" + struct.pack("<f", float(f"{x:.{figures}g}"))


class _Layer:
    def __init__(self, figures: Optional[int] = None) -> None:
        self.figures = figures
        self.head: list[bytes] = []   # name, extent, version
        self.features: list[bytes] = []
        self.keys: dict[bytes, int] = {}
        self.values: dict[bytes, int] = {}

    def add(self, data: bytes, keep: Callable[[str], bool]) -> None:
        fields = list(_fields(data))
        keys = [v for n, _, v, _ in fields if n == 3]
        values = [v for n, _, v, _ in fields if n == 4]
        kept = {i: self.keys.setdefault(k, len(self.keys)) for i, k in enumerate(keys) if keep(k.decode())}
        if not self.head:
            self.head = [raw for n, _, _, raw in fields if n not in (2, 3, 4)]
        moved: dict[int, int] = {}
        for n, _, feature, _ in fields:
            if n != 2:
                continue
            parts = []
            for number, _, value, raw in _fields(feature):
                if number != 2:
                    parts.append(raw)
                    continue
                tags, i = bytearray(), 0
                while i < len(value):
                    k, i = _varint(value, i)
                    v, i = _varint(value, i)
                    if k in kept:
                        if v not in moved:
                            moved[v] = self.values.setdefault(_short(values[v], self.figures), len(self.values))
                        tags += _encode(kept[k]) + _encode(moved[v])
                parts.append(_message(2, bytes(tags)))
            self.features.append(_message(2, b"".join(parts)))

    def encode(self) -> bytes:
        return _message(3, b"".join([*self.head, *self.features, *(_message(3, k) for k in self.keys), *(_message(4, v) for v in self.values)]))


def merge_tiles(tiles: Sequence[bytes], keep: Optional[Collection[str]] = None, figures: Optional[int] = None) -> bytes:
    """One Mapbox vector tile from several of the same position.

    Args:
        tiles: Uncompressed tiles; layers of one name are joined.
        keep: Property names kept; names starting with ``_`` (ids) always are. None keeps all.
        figures: Significant figures of fractional values; None leaves them.

    Returns:
        The tile.
    """
    wanted = None if keep is None else set(keep)

    def kept(name: str) -> bool:
        return wanted is None or name.startswith("_") or name in wanted

    layers: dict[bytes, _Layer] = {}
    for tile in tiles:
        for number, _, layer, _ in _fields(tile):
            if number == 3:
                name = next(v for n, _, v, _ in _fields(layer) if n == 1)
                layers.setdefault(name, _Layer(figures)).add(layer, kept)
    return b"".join(x.encode() for x in layers.values())


def _task(args: tuple) -> list[bytes]:
    batch, keep, figures = args
    return [gzip.compress(merge_tiles([gzip.decompress(t) if t[:2] == b"\x1f\x8b" else t for t in tiles], keep, figures), 6) for tiles in batch]


def merge_pmtiles(paths: Sequence[Union[str, Path]], out: Union[str, Path], keep: Optional[Collection[str]] = None, workers: int = 8,
                  figures: Optional[int] = None) -> Path:
    """Merges vector PMTiles archives into one.

    Args:
        paths: The archives.
        out: Archive written.
        keep: Property names kept (:func:`merge_tiles`).
        workers: Processes; 1 runs in this one.
        figures: Significant figures of fractional values; None leaves them.

    Returns:
        ``out``.

    Raises:
        ValueError: Without archives.
    """
    if not paths:
        raise ValueError("no archives to merge")
    files = [open(p, "rb") for p in paths]
    try:
        sources = [MmapSource(f) for f in files]
        headers, layers, index = [], {}, {}
        for n, source in enumerate(sources):
            reader = Reader(source)
            headers.append(reader.header())
            for layer in reader.metadata().get("vector_layers", []):
                merged = layers.setdefault(layer["id"], dict(layer, fields={}))
                merged["fields"].update({k: v for k, v in layer.get("fields", {}).items() if keep is None or k.startswith("_") or k in keep})
                merged["minzoom"] = min(merged.get("minzoom", 99), layer.get("minzoom", 99))
                merged["maxzoom"] = max(merged.get("maxzoom", 0), layer.get("maxzoom", 0))
            for zxy, data in all_tiles(source):
                index.setdefault(zxy_to_tileid(*zxy), []).append(data)   # compressed, small
        ids = sorted(index)
        tasks = [([index[i] for i in ids[a:a + BATCH]], keep, figures) for a in range(0, len(ids), BATCH)]
        out = Path(out)
        out.parent.mkdir(parents=True, exist_ok=True)
        pool = ProcessPoolExecutor(workers) if workers > 1 and len(tasks) > 1 else None
        try:
            with open(out, "wb") as f:
                writer = Writer(f)
                tile_ids = iter(ids)
                for batch in (pool.map(_task, tasks) if pool else map(_task, tasks)):
                    for data in batch:
                        writer.write_tile(next(tile_ids), data)
                header = {"tile_type": TileType.MVT, "tile_compression": Compression.GZIP, "min_zoom": min(h["min_zoom"] for h in headers), "max_zoom": max(h["max_zoom"] for h in headers)}
                for key, pick in (("min_lon_e7", min), ("min_lat_e7", min), ("max_lon_e7", max), ("max_lat_e7", max)):
                    header[key] = pick(h[key] for h in headers)
                header["center_zoom"] = header["min_zoom"]
                header["center_lon_e7"] = (header["min_lon_e7"] + header["max_lon_e7"]) // 2
                header["center_lat_e7"] = (header["min_lat_e7"] + header["max_lat_e7"]) // 2
                writer.finalize(header, json.loads(json.dumps({"vector_layers": list(layers.values())})))
        finally:
            if pool:
                pool.shutdown()
    finally:
        for f in files:
            f.close()
    return out


def merge_level(tiles_dir: Union[str, Path], level: str, keep: Optional[Collection[str]] = None, workers: int = 8) -> Optional[Path]:
    """Replaces ``<tiles_dir>/<level>/chunk_*.pmtiles`` by ``<tiles_dir>/<level>.pmtiles``; None without chunks."""
    folder = Path(tiles_dir) / level
    chunks = sorted(folder.glob("chunk_*.pmtiles"))
    if not chunks:
        return None
    out = merge_pmtiles(chunks, Path(tiles_dir) / f"{level}.pmtiles", keep, workers)
    shutil.rmtree(folder)
    return out


def merged(writer: Callable, keep: Optional[Collection[str]] = None) -> Callable:
    """A writer of one level (``fancymaps.tiles.units``) whose chunks become one archive."""
    def run(level_name: str, id_col: str, property_cols: Sequence[str], min_zoom: int, max_zoom: int, tiles_dir: Union[str, Path]) -> None:
        """Tiles the level, then merges it."""
        writer(level_name, id_col, property_cols, min_zoom, max_zoom, tiles_dir)
        merge_level(tiles_dir, level_name, keep)

    return run
