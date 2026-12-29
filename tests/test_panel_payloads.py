"""Panel options are validated and give JSON payloads; their script files exist."""
import json
from pathlib import Path

import pytest

import fancymaps
from fancymaps import panels as P

FRONTEND = Path(fancymaps.__file__).parent / "frontend"


def stats():
    return P.StatsPanel([
        P.Distribution(["temp"], ["people"]),
        P.Correlation(["rent"], ["temp", "people"], weight="people"),
        P.Ranking({"town": [{"id": "a", "name": "A", "rent": 1.0}]}, [{"key": "rent"}]),
    ])


def test_payload_and_scripts():
    panel = stats()
    data = json.loads(json.dumps(panel.payload()))
    assert [t["name"] for t in data["tabs"]] == ["distribution", "correlation", "ranking"]
    files = panel.scripts() + P.Controls().scripts() + P.Legend().scripts()
    assert len(panel.scripts()) == len(set(panel.scripts()))
    assert all((FRONTEND / f).is_file() for f in files)


@pytest.mark.parametrize("make", [
    lambda: P.Distribution([], ["a"]),
    lambda: P.Distribution(["a"], ["b"], view="pie"),
    lambda: P.Correlation([]),
    lambda: P.Ranking({"x": [{"name": "n"}]}, [{"key": "a"}]),
    lambda: P.Controls(opacity=2),
    lambda: P.Legend([{"type": "ramp"}]),
    lambda: P.StatsPanel([]),
])
def test_invalid(make):
    with pytest.raises(ValueError):
        make()
