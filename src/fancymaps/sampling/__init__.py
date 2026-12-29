"""Samples of map cells that the browser computes statistics on.

:func:`sample_table` packs one area sample into the page; :func:`build` writes a nested, tiled store (``frontend/sampledb.js`` reads it).
"""
from .area import area_sample, calibrate
from .nested import build_nested, h3_parent, rank_key
from .quadrature import pick
from .store import build, write_store
from .table import decode, sample_table

__all__ = ["area_sample", "calibrate", "build", "build_nested", "write_store", "h3_parent", "pick", "rank_key", "sample_table", "decode"]
