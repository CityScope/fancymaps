"""Fast vector tile generation using freestiler (Rust-powered)."""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Any, Optional, Sequence, Union

try:
    from freestiler import (
        freestile,
        freestile_file,
        freestile_query,
        freestile_h3,  # noqa: F401
    )

    HAS_FREESTILER = True
except ImportError:
    HAS_FREESTILER = False
    freestile = None
    freestile_file = None
    freestile_query = None


def generate_pmtiles_from_geoparquet(
    input_path: Union[str, Path],
    output_path: Union[str, Path],
    layer_name: str,
    min_zoom: int = 0,
    max_zoom: int = 14,
    property_cols: Optional[Sequence[str]] = None,
    tile_format: str = "mvt",
    **kwargs: Any,
) -> Path:
    """Generate PMTiles directly from a GeoParquet file.

    Args:
        input_path: Path to GeoParquet file
        output_path: Output .pmtiles file path
        layer_name: Name of the layer in the PMTiles
        min_zoom: Minimum zoom level (default: 0)
        max_zoom: Maximum zoom level (default: 14)
        property_cols: Columns to include as properties (default: all non-geometry)
        tile_format: 'mvt' or 'mlt' (default: 'mvt' for compatibility)
        **kwargs: Additional arguments passed to freestile_file()

    Returns:
        Path to the generated .pmtiles file
    """
    if not HAS_FREESTILER:
        raise ImportError(
            "freestiler is required for fast tile generation. "
            "Install with: pip install freestiler"
        )

    input_path = Path(input_path)
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # Build property list if not specified
    if property_cols is None:
        # freestile_file will include all columns except geometry by default
        property_cols = []

    freestile_file(
        str(input_path.absolute()),
        str(output_path),
        layer_name=layer_name,
        min_zoom=min_zoom,
        max_zoom=max_zoom,
        tile_format=tile_format,
        **kwargs,
    )

    return output_path


def generate_xyz_tiles_from_geoparquet(
    input_path: Union[str, Path],
    output_dir: Union[str, Path],
    layer_name: str,
    min_zoom: int = 0,
    max_zoom: int = 14,
    property_cols: Optional[Sequence[str]] = None,
    tile_format: str = "mvt",
    extract_pmtiles: bool = True,
    overwrite: bool = True,
    quiet: bool = False,
    **kwargs: Any,
) -> Path:
    """XYZ ``.pbf`` tree ``{output_dir}/{layer_name}/{z}/{x}/{y}.pbf`` from a GeoParquet file.

    Args:
        input_path: GeoParquet file.
        output_dir: Root folder.
        layer_name: Layer and folder name.
        min_zoom: First zoom.
        max_zoom: Last zoom.
        property_cols: Columns kept.
        tile_format: ``mvt`` or ``mlt``.
        extract_pmtiles: False writes only the PMTiles.
        overwrite: Replace the folder.
        quiet: No messages.
        **kwargs: For ``freestile_file``.

    Returns:
        The layer folder, or the PMTiles path.

    Raises:
        ImportError: Without freestiler.
        FileNotFoundError: Without the input.
    """
    if not HAS_FREESTILER:
        raise ImportError(
            "freestiler is required for fast tile generation. "
            "Install with: pip install freestiler"
        )

    input_path = Path(input_path)
    output_dir = Path(output_dir)

    if not input_path.exists():
        raise FileNotFoundError(f"Input file not found: {input_path}")

    # If extract_pmtiles is False, just generate PMTiles
    if not extract_pmtiles:
        pmtiles_path = output_dir / f"{layer_name}.pmtiles"
        return generate_pmtiles_from_geoparquet(
            input_path,
            pmtiles_path,
            layer_name,
            min_zoom=min_zoom,
            max_zoom=max_zoom,
            property_cols=property_cols,
            tile_format=tile_format,
            **kwargs,
        )

    # Step 1: Generate PMTiles with freestiler
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_pmtiles = Path(tmpdir) / f"{layer_name}.pmtiles"

        if not quiet:
            print(f"Generating PMTiles for {layer_name}...")

        freestile_file(
            str(input_path.absolute()),
            str(tmp_pmtiles),
            layer_name=layer_name,
            min_zoom=min_zoom,
            max_zoom=max_zoom,
            tile_format=tile_format,
            quiet=quiet,
            **kwargs,
        )

        if not quiet:
            print(f"  PMTiles: {tmp_pmtiles.stat().st_size / 1024 / 1024:.2f} MB")

        # Step 2: Extract XYZ from PMTiles
        # Note: output_dir is the root tiles directory, and we want
        # output_dir/layer_name/{z}/{x}/{y}.pbf structure
        # This matches what build_city_map expects (tiles_dir/layer_name/...)
        layer_output_dir = output_dir / layer_name

        if not quiet:
            print(f"Extracting XYZ tiles to {layer_output_dir}...")

        # Import here to avoid circular imports
        from .xyz import extract_xyz_from_pmtiles

        result = extract_xyz_from_pmtiles(
            tmp_pmtiles,
            output_dir,
            layer_name=layer_name,
            overwrite=overwrite,
            quiet=quiet,
        )

        return result






# ============================================================================
# High-level API for HierarchyMap
# ============================================================================
