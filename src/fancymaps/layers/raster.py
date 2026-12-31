"""``Raster``: a GeoTIFF or an array as a picture in web mercator, embedded in the page."""
from __future__ import annotations

import base64
import io
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple, Union

import geopandas as gpd
import numpy as np
from shapely.geometry import box

from ..style.colorby import category_key
from .vector import Layer

_R = 6378137.0
_MAX_LAT = 85.05
_HIST_BINS = 20


def _merc_y(lat: np.ndarray) -> np.ndarray:
    """Web mercator north of latitudes, metres."""
    return np.log(np.tan(np.pi / 4 + np.radians(lat) / 2)) * _R


def _lat_of(y: np.ndarray) -> np.ndarray:
    """Latitude of web mercator norths."""
    return np.degrees(2 * np.arctan(np.exp(y / _R)) - np.pi / 2)


def _shape_for(width: float, height: float, max_pixels: int) -> Tuple[int, int]:
    """``(rows, columns)`` with the ratio of a mercator box and at most ``max_pixels``."""
    ratio = width / height
    rows = max(2, int(np.sqrt(max_pixels / ratio)))
    return rows, max(2, int(rows * ratio))


def warp_array(bands: np.ndarray, bounds: Sequence[float], max_pixels: int) -> np.ndarray:
    """Resamples ``[band, row, column]`` on a regular longitude and latitude grid to web mercator rows.

    Args:
        bands: North row first.
        bounds: ``(west, south, east, north)`` in degrees.
        max_pixels: Largest number of pixels of the result.

    Returns:
        ``[band, rows, columns]``, nearest pixel.
    """
    west, south, east, north = bounds
    y0, y1 = _merc_y(np.array([south, north]))
    rows, cols = _shape_for(np.radians(east - west) * _R, y1 - y0, min(max_pixels, bands.shape[1] * bands.shape[2] * 4))
    lat = _lat_of(y1 - (np.arange(rows) + 0.5) / rows * (y1 - y0))
    at_row = np.clip(((north - lat) / (north - south) * bands.shape[1]).astype(int), 0, bands.shape[1] - 1)
    at_col = np.clip(((np.arange(cols) + 0.5) / cols * bands.shape[2]).astype(int), 0, bands.shape[2] - 1)
    return bands[:, at_row][:, :, at_col]


def read_geotiff(path: Union[str, Path], max_pixels: int, nearest: bool) -> Tuple[np.ndarray, List[float]]:
    """Bands of a GeoTIFF reprojected to web mercator, with NaN where there is no data.

    Args:
        path: File with a coordinate system.
        max_pixels: Largest number of pixels.
        nearest: Nearest pixel (classes) instead of bilinear.

    Returns:
        ``(bands, (west, south, east, north) in degrees)``.

    Raises:
        ImportError: Without ``fancymaps[raster]``.
        ValueError: No coordinate system.
    """
    import rasterio
    from rasterio.transform import from_bounds
    from rasterio.warp import Resampling, reproject, transform_bounds

    with rasterio.open(path) as src:
        if src.crs is None:
            raise ValueError(f"{path} has no coordinate system")
        west, south, east, north = transform_bounds(src.crs, "EPSG:4326", *src.bounds)
        south, north = max(south, -_MAX_LAT), min(north, _MAX_LAT)
        x0, x1 = np.radians([west, east]) * _R
        y0, y1 = _merc_y(np.array([south, north]))
        rows, cols = _shape_for(x1 - x0, y1 - y0, max_pixels)
        transform = from_bounds(x0, y0, x1, y1, cols, rows)
        bands = np.full((src.count, rows, cols), np.nan)
        for b in range(src.count):
            reproject(rasterio.band(src, b + 1), bands[b], src_transform=src.transform, src_crs=src.crs,
                      src_nodata=src.nodata, dst_transform=transform, dst_crs="EPSG:3857", dst_nodata=np.nan,
                      resampling=Resampling.nearest if nearest else Resampling.bilinear)
    return bands, [float(west), float(south), float(east), float(north)]


def _png(rgba: np.ndarray) -> str:
    """``data:`` URL of an RGBA picture."""
    from PIL import Image

    buffer = io.BytesIO()
    Image.fromarray(rgba, "RGBA").save(buffer, format="PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")


class Raster(Layer):
    """A raster: one band along a colour map or in classes, or three bands as red, green, blue.

    Args:
        source: GeoTIFF path, or an array ``[row, column]`` or ``[band, row, column]``, north first.
        bounds: ``(west, south, east, north)`` in degrees, needed for arrays.
        name: Name on the map.
        cmap: Matplotlib map name or hex colours, for one band.
        domain: ``(low, high)``; default the 2nd and 98th percentiles.
        classes: ``{pixel value: colour}`` for class rasters.
        labels: ``{pixel value: text}`` of the classes.
        rgb: Bands (from 1) used as red, green, blue; default the first three when there are three or more.
        nodata: Extra value without data.
        unit: Unit of the values.
        opacity: 0 to 1.
        max_pixels: Pixels of the picture in the page, at most.
        label: Legend title; default the name.
        opacity_slider: A slider of its opacity in the map controls.
        info: Text behind the "i" button of the raster in the controls.
        visible: False starts the raster hidden; the controls show it.

    Raises:
        ValueError: An array without bounds or of a wrong shape.
    """

    kind = "raster"

    def __init__(self, source: Any, bounds: Optional[Sequence[float]] = None, name: str = "Raster",
                 cmap: Union[str, Sequence[str]] = "viridis", domain: Optional[Sequence[float]] = None,
                 classes: Optional[Mapping] = None, labels: Optional[Mapping] = None, rgb: Optional[Sequence[int]] = None,
                 nodata: Optional[float] = None, unit: str = "", opacity: float = 0.7, max_pixels: int = 600_000,
                 label: Optional[str] = None, opacity_slider: bool = False, info: str = "", visible: bool = True) -> None:
        if not 0 <= opacity <= 1:
            raise ValueError("opacity is between 0 and 1")
        if isinstance(source, (str, Path)):
            bands, bounds = read_geotiff(source, max_pixels, bool(classes))
        else:
            bands = np.ma.filled(np.ma.asarray(source).astype(float), np.nan)
            bands = bands[None] if bands.ndim == 2 else bands
            if bounds is None or bands.ndim != 3:
                raise ValueError("an array needs bounds=(west, south, east, north) and 2 or 3 dimensions")
            bounds = [float(v) for v in bounds]
            bands = warp_array(bands, bounds, max_pixels)
        if nodata is not None:
            bands = np.where(bands == nodata, np.nan, bands)
        self.bounds, self.name, self.opacity, self.unit, self.label = list(bounds), name, opacity, unit, label
        self.table = gpd.GeoDataFrame(geometry=[box(*bounds)], crs=4326)
        self.popup, self.columns, self.scales, self.popup_js, self.color = [], [], {}, None, "#888888"
        self.opacity_slider, self.info, self.visible = opacity_slider, info, visible
        if rgb is None and len(bands) >= 3 and not classes:
            rgb = (1, 2, 3)
        if rgb:
            self.image, self.item = self._composite(bands, rgb, domain)
        elif classes:
            self.image, self.item = self._classes(bands[0], classes, labels or {})
        else:
            self.image, self.item = self._ramp(bands[0], cmap, domain)

    @staticmethod
    def _composite(bands: np.ndarray, rgb: Sequence[int], domain: Optional[Sequence[float]]) -> tuple:
        """Picture of three bands. Bytes (0 to 255) are kept as they are."""
        chosen = np.stack([bands[i - 1] for i in rgb])
        valid = np.isfinite(chosen).all(axis=0)
        known = chosen[:, valid]
        if domain is not None:
            low, high = domain
        elif known.size and known.min() >= 0 and known.max() <= 255:
            low, high = 0.0, 255.0 if known.max() > 1.5 else 1.0
        else:
            low, high = np.percentile(known, [2, 98]) if known.size else (0.0, 1.0)
        image = np.zeros(chosen.shape[1:] + (4,), np.uint8)
        image[..., :3] = np.moveaxis(np.clip(np.nan_to_num((chosen - low) / max(high - low, 1e-9)) * 255, 0, 255), 0, -1)
        image[..., 3] = np.where(valid, 255, 0)
        return image, {"type": "layer", "shape": "fill", "colors": ["#d55e00", "#009e73", "#0072b2"]}

    @staticmethod
    def _classes(band: np.ndarray, classes: Mapping, labels: Mapping) -> tuple:
        """Picture and legend (with the share of pixels) of a class raster."""
        image = np.zeros(band.shape + (4,), np.uint8)
        names = {category_key(k): str(v) for k, v in labels.items()}
        categories, counts = {}, []
        for value, color in classes.items():
            hit = band == value
            image[hit] = [*(int(color[i:i + 2], 16) for i in (1, 3, 5)), 255]
            key = category_key(value)
            categories[names.get(key, key)] = color
            counts.append(int(hit.sum()))
        total = sum(counts) or 1
        return image, {"type": "raster_classes", "categories": categories, "shares": [c / total for c in counts]}

    def _ramp(self, band: np.ndarray, cmap: Any, domain: Optional[Sequence[float]]) -> tuple:
        """Picture and legend (with histogram) of one band."""
        from matplotlib import colormaps
        from matplotlib.colors import LinearSegmentedColormap, to_hex

        known = band[np.isfinite(band)]
        if domain is None:
            domain = np.percentile(known, [2, 98]) if known.size else (0.0, 1.0)
        low, high = float(domain[0]), float(domain[1])
        flat = high - low <= 1e-9 * max(abs(low), abs(high))   # constant values: one colour, one bar
        if flat:
            high = low
        colors = colormaps[cmap] if isinstance(cmap, str) else LinearSegmentedColormap.from_list("raster", list(cmap))
        share = np.zeros_like(band) if flat else np.clip((band - low) / (high - low), 0, 1)
        image = (colors(np.nan_to_num(share)) * 255).astype(np.uint8)
        image[..., 3] = np.where(np.isfinite(band), 255, 0)
        place = np.zeros(known.size, int) if flat else ((np.clip(known, low, high) - low) / (high - low) * _HIST_BINS).astype(int)
        counts = np.bincount(np.clip(place, 0, _HIST_BINS - 1), minlength=_HIST_BINS)
        item = {"type": "raster", "domain": [low, high], "colors": [to_hex(colors(t)) for t in np.linspace(0, 1, 9)],
                "hist": counts.tolist(), "unit": self.unit}
        return image, item

    def legend_items(self) -> List[Dict[str, Any]]:
        """The legend of the raster."""
        return [{**self.item, "title": self.label or self.name, "layers": [f"fm:{self.name}"]}]

    def spec(self) -> Dict[str, Any]:
        """Everything the page needs."""
        west, south, east, north = self.bounds
        hidden = {} if self.visible else {"visible": False}
        # classes keep their colours: no blending between pixels
        crisp = {"raster-resampling": "nearest"} if self.item["type"] == "raster_classes" else {}
        return {**hidden, "id": self.name, "type": "raster", "popup": [], "url": _png(self.image), "opacity": self.opacity,
                "coordinates": [[west, north], [east, north], [east, south], [west, south]],
                "paint": {"raster-opacity": self.opacity, "raster-fade-duration": 0, **crisp}}
