"""Small page data: rounded numbers, and large layers packed by column with integer coordinates."""
from __future__ import annotations

import base64
import gzip
import json
from typing import Any, Dict, List

import numpy as np
import pandas as pd
import shapely

#: decimals of longitude and latitude (about 0.1 m)
COORD_DECIMALS = 6
#: layers with at least this many features are packed
PACK_ROWS = 1000
_DEPTH_DECIMALS = 2


def round_geometry(geometry: np.ndarray) -> np.ndarray:
    """Geometries with rounded coordinates; Z is kept to centimetres.

    Args:
        geometry: Shapely geometries in EPSG:4326.

    Returns:
        New geometries with the same vertices.
    """
    deep = bool(np.any(shapely.has_z(geometry)))
    xy = shapely.get_coordinates(geometry, include_z=deep)
    xy[:, :2] = np.round(xy[:, :2], COORD_DECIMALS)
    if deep:
        xy[:, 2] = np.round(xy[:, 2], _DEPTH_DECIMALS)
    return shapely.set_coordinates(np.array(geometry, dtype=object), xy)


def round_floats(table: pd.DataFrame) -> pd.DataFrame:
    """The table with float columns at 7 significant figures; whole numbers are kept.

    Args:
        table: Properties of the features.

    Returns:
        A new table.
    """
    out = table.copy()
    for column in out.columns:
        if pd.api.types.is_float_dtype(out[column]):
            values = out[column].to_numpy(float, na_value=np.nan)
            out[column] = [v if v.is_integer() else float(f"{v:.7g}") for v in values.tolist()]
    return out


def _parts(geometry: Dict[str, Any], flat: List[List[float]]) -> Any:
    """``[type, structure]`` of one GeoJSON geometry; appends its vertices to ``flat``."""
    kind, coords = geometry["type"], geometry.get("coordinates")

    def take(node: Any) -> Any:
        if isinstance(node[0], (int, float)):
            flat.append(node)
            return None
        if isinstance(node[0][0], (int, float)):
            flat.extend(node)
            return len(node)
        return [take(child) for child in node]

    return [kind, take(coords)]


def pack(collection: Dict[str, Any]) -> Dict[str, Any]:
    """A FeatureCollection as gzip and base64 of columns and delta-coded integer coordinates.

    Small collections are returned unchanged. The page reads both (``frontend/decode.js``).

    Args:
        collection: GeoJSON.

    Returns:
        The collection, or ``{"packed": text}``.
    """
    features = collection["features"]
    if len(features) < PACK_ROWS:
        return collection
    flat: List[List[float]] = []
    shapes = [_parts(f["geometry"], flat) for f in features]
    xy = np.rint(np.array([p[:2] for p in flat], float) * 10 ** COORD_DECIMALS).astype(np.int64)
    delta = np.diff(xy, axis=0, prepend=np.zeros((1, 2), np.int64))
    names = list(features[0]["properties"])
    body: Dict[str, Any] = {"shapes": shapes, "xy": delta.ravel().tolist(),
                            "cols": {n: [f["properties"].get(n) for f in features] for n in names}}
    if flat and len(flat[0]) > 2:
        body["z"] = [p[2] for p in flat]
    text = json.dumps(body, separators=(",", ":"), default=str)
    return {"packed": base64.b64encode(gzip.compress(text.encode("utf-8"), 6, mtime=0)).decode("ascii")}
