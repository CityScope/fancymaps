"""pycensus.stats.controlled against numpy, and the browser's arithmetic against pycensus on the same data."""
from pathlib import Path

import numpy as np
import pytest

import fancymaps

h3 = pytest.importorskip("h3")
controlled = pytest.importorskip("pycensus.stats.controlled")
from pycensus.stats import folds  # noqa: E402

FRONTEND = Path(fancymaps.__file__).parent / "frontend"


@pytest.fixture(scope="module")
def data():
    cells = sorted(h3.grid_disk(h3.latlng_to_cell(42.373, -71.11, 10), 30))
    n = len(cells)
    lat = np.array([h3.cell_to_latlng(c)[0] for c in cells])
    rng = np.random.default_rng(1)
    density = np.exp(8 + 40 * (lat - 42.37) + rng.normal(0, 0.6, n))
    x = rng.normal(0, 1, n)
    other = rng.gamma(2, 1, n)
    other[rng.random(n) < 0.15] = np.nan
    y = 0.3 * np.log(density) + 0.5 * x + 0.2 * np.nan_to_num(other) + rng.normal(0, 0.4, n)
    weight = rng.gamma(2, 20, n)
    return {"target": y, "control": density, "weight": weight, "cells": cells,
            "variables": {"x": x, "other": other, "copy": x * 2 + 1, "noise": rng.normal(0, 1, n)}}


@pytest.fixture(scope="module")
def result(data):
    return controlled.correlation(data["target"], data["control"], data["weight"], data["variables"],
                                  folds.spatial_groups(data["cells"]), seed=0)


def test_slope_and_reference_match_numpy(data, result):
    w, y, x = data["weight"], data["target"], data["variables"]["x"]
    z = (x - np.average(x, weights=w)) / np.sqrt(np.average((x - np.average(x, weights=w)) ** 2, weights=w))
    log = np.log(data["control"])
    zl = (log - np.average(log, weights=w)) / np.sqrt(np.average((log - np.average(log, weights=w)) ** 2, weights=w))
    reference = np.sum(w * zl * (y - np.average(y, weights=w))) / np.sum(w * zl ** 2)
    assert result["reference_slope"] == pytest.approx(reference, rel=1e-4)
    row = next(v for v in result["variables"] if v["name"] in ("x", "copy"))
    from pycensus.stats import design
    base = np.column_stack([np.ones(len(y)), design.spline_basis(log, 6, True)])
    sw = np.sqrt(w)[:, None]
    rz = z - base @ np.linalg.lstsq(base * sw, z * sw[:, 0], rcond=None)[0]
    ry = y - base @ np.linalg.lstsq(base * sw, y * sw[:, 0], rcond=None)[0]
    assert row["slope"] == pytest.approx(np.sum(w * rz * ry) / np.sum(w * rz ** 2), rel=1e-3)


def test_duplicates_dropped_and_signal_found(result):
    names = [v["name"] for v in result["variables"]]
    assert ("x" in names) != ("copy" in names)
    gains = {v["name"]: v["gain"] for v in result["variables"]}
    assert max(gains.values()) > 0.2 and abs(gains["noise"]) < 0.02
    assert result["r2_top"] > result["r2_density"]


def test_browser_matches_pycensus(data, result):
    sync_api = pytest.importorskip("playwright.sync_api")
    payload = {k: (v.tolist() if isinstance(v, np.ndarray) else v) for k, v in data.items() if k != "variables"}
    payload["variables"] = {k: [None if np.isnan(a) else float(a) for a in v] for k, v in data["variables"].items()}
    with sync_api.sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.add_script_tag(content=(FRONTEND / "math_heldout.js").read_text(encoding="utf-8"))
        got = page.evaluate("d => FancyMaps.heldout.controlled({...d, variables: Object.fromEntries(Object.entries(d.variables)"
                            ".map(([k, v]) => [k, v.map(a => a === null ? NaN : a)]))})", payload)
        browser.close()
    assert got["n"] == result["n"]
    for key in ("r2_density", "r2_top", "reference_slope"):
        assert got[key] == pytest.approx(result[key], abs=2e-3), key
    mine = {v["name"]: v for v in got["variables"]}
    theirs = {v["name"]: v for v in result["variables"]}
    assert set(mine) - {"x", "copy"} == set(theirs) - {"x", "copy"}
    for name in set(mine) & set(theirs):
        for key in ("gain", "slope", "influence"):
            assert mine[name][key] == pytest.approx(theirs[name][key], abs=3e-3), (name, key)
