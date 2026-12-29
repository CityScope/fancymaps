"""The weighted samples: a unit's means kept with a few rows, an area's figures with a few thousand."""
import numpy as np

from fancymaps import sampling as S


def _unit(n, columns=20, seed=0):
    rng = np.random.default_rng(seed)
    base = rng.uniform(0, 100, (n, 3))
    return np.clip(base @ rng.dirichlet(np.ones(3), columns).T + rng.normal(0, 4, (n, columns)), 0, 100), rng.gamma(2, 20, n)


def test_rows_do_not_grow_with_the_unit():
    for n in (30, 1000, 50_000):
        v, w = _unit(n)
        pos, share, err = S.pick(v, w, 1.0)
        assert err <= 1.0 and len(pos) <= v.shape[1] + 1 and abs(share.sum() - 1) < 1e-9 and (share > 0).all()
        assert np.abs(share @ v[pos] - w @ v / w.sum()).max() <= 1.0 + 1e-6


def test_rows_at_hand_are_used_first():
    v, w = _unit(500)
    first, _, _ = S.pick(v, w, 1.0)
    again, _, err = S.pick(v, w, 1.0, have=first)
    assert set(again) <= set(first) and err <= 1.0


def test_min_rows_hold_for_values_not_given():
    v, w = _unit(3000, 40)
    full = w @ v / w.sum()
    few, many = (np.abs(s @ v[p] - full)[20:].mean() for p, s, _ in (S.pick(v[:, :20], w, 1.0), S.pick(v[:, :20], w, 1.0, min_rows=40)))
    assert many < few


def test_area_sample_keeps_means_distributions_and_correlations():
    v, w = _unit(40_000, 12)
    cols = {str(i): v[:, i] for i in range(12)}
    idx, wi = S.area_sample(cols, w, 3000)
    assert len(idx) <= 3000 and abs(wi.sum() / w.sum() - 1) < 1e-6
    assert np.abs(wi @ v[idx] / wi.sum() - w @ v / w.sum()).max() < 1e-3
    for i in range(12):
        for q in np.quantile(v[:, i], (0.1, 0.5, 0.9)):
            assert abs(w[v[:, i] <= q].sum() / w.sum() - wi[v[idx, i] <= q].sum() / wi.sum()) < 0.03
    r = lambda a, z: np.cov(a.T, aweights=z)[0, 1:] / np.sqrt(np.diag(np.cov(a.T, aweights=z))[0] * np.diag(np.cov(a.T, aweights=z))[1:])  # noqa: E731
    assert np.abs(r(v, w) - r(v[idx], wi)).max() < 0.05
