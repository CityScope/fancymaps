"""Colour scales, legends and colour-by settings."""
from __future__ import annotations

from .colorby import ColorBy
from .colors import ColorSpec, build_vector_tile_layer_styles_js
from .legend import build_legend

__all__ = ["ColorBy", "ColorSpec", "build_vector_tile_layer_styles_js", "build_legend"]
