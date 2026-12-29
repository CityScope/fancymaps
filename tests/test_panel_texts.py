"""No map text can be missed."""
from pathlib import Path

import fancymaps
from fancymaps import i18n
from fancymaps.i18n.check import check, literals


def test_table_is_complete():
    found = check("fancymaps")
    assert {k: found[k] for k in ("missing", "unused", "languages", "holes")} == {"missing": [], "unused": [], "languages": [], "holes": []}


def test_panels_have_no_literal_texts():
    files = {p.name for p in (Path(fancymaps.__file__).parent / "frontend").glob("*.js")}
    assert [x for x in check("fancymaps")["literal"] if x[0] in files] == []


def test_templates_have_no_literal_texts():
    assert check("fancymaps")["literal"] == []


def test_literals_are_found():
    source = """x = '<button title="Map settings">Go</button>'; y.textContent = 'Whole area'; z = 'Ranking';"""
    assert literals(source) >= {"Map settings", "Go", "Whole area", "Ranking"}


def test_t():
    assert i18n.t("rank.go", "es") == "Ir allí"
    assert i18n.t("cor.partial", name="rent") == "At the same rent"
    assert "window.FM_TEXTS=" in i18n.script(languages=["es"])
