"""The sample store and the inline sample: numbers against numpy, and the same bytes as the store format transitLOS writes."""
import filecmp
from pathlib import Path

import numpy as np
import pytest

from fancymaps import sampling as S

h3 = pytest.importorskip("h3")


def invented(n: int = 6000, seed: int = 0):
    rng = np.random.default_rng(seed)
    cells = sorted(h3.grid_disk(h3.latlng_to_cell(42.373, -71.11, 9), 50))[:n]
    ids = np.array([int(c, 16) for c in cells], np.uint64)
    ll = np.array([h3.cell_to_latlng(c)[::-1] for c in cells])
    people = rng.gamma(1.5, 40, n)
    temp = 10 + 8 * (ll[:, 1] - ll[:, 1].min()) / np.ptp(ll[:, 1]) + rng.normal(0, 1, n)
    return ids, ll, people, temp


def store(module, out: Path):
    ids, ll, people, temp = invented()
    units, uids = [], {}
    for r in (6, 7):
        un, inv = np.unique(S.h3_parent(ids, r), return_inverse=True)
        units.append((f"h3_{r}", inv))
        uids[f"h3_{r}"] = [format(int(x), "x") for x in un]
    return module.build(out, ids, people, module.rank_key([temp]), None, units, uids, {"temp": temp}, tile_res=5, tol=0.5,
                        extra_groups={"data": {"temp": temp.astype(np.float32)}}, lonlat=ll, implicit=["h3_6", "h3_7"], gzip=True)


def test_unit_means_are_kept(tmp_path):
    ids, _, people, temp = invented()
    index = store(S, tmp_path)
    assert max(index["error"].values()) <= 0.5
    assert (tmp_path / "index.json").is_file() and index["groups"]["core"][1]["name"] == "pop"


def test_same_bytes_as_geohierarchy(tmp_path):
    old = pytest.importorskip("geohierarchy.maps.sampledb")
    store(S, tmp_path / "new")
    store(old, tmp_path / "old")
    names = sorted(p.name for p in (tmp_path / "old").iterdir())
    assert names == sorted(p.name for p in (tmp_path / "new").iterdir())
    _, mismatch, errors = filecmp.cmpfiles(tmp_path / "old", tmp_path / "new", names, shallow=False)
    assert not mismatch and not errors


def test_sample_table_keeps_means_and_totals():
    rng = np.random.default_rng(1)
    n = 5000
    people, workplaces = rng.gamma(2, 30, n), rng.gamma(1, 10, n)
    rent = 500 + 2 * people + rng.normal(0, 50, n)
    t = S.sample_table({"people": people, "workplaces": workplaces, "rent": rent}, "people", counts=["workplaces"], rows=800)
    w = S.decode(t["columns"]["people"]).astype(float)
    assert t["n"] <= 800 and t["cells"] == n
    assert w.sum() == pytest.approx(people.sum(), rel=1e-4)
    assert S.decode(t["columns"]["workplaces"]).sum() == pytest.approx(workplaces.sum(), rel=1e-4)
    assert np.average(S.decode(t["columns"]["rent"]), weights=w) == pytest.approx(np.average(rent, weights=people), rel=2e-3)


def test_sample_table_errors():
    with pytest.raises(KeyError):
        S.sample_table({"a": [1]}, "people")
    with pytest.raises(ValueError):
        S.sample_table({"people": [1, 2], "a": [1]}, "people")
