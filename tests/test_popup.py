"""``Popup``: options, an own section, a style and a whole own card, drawn in a headless browser."""
import os
from pathlib import Path

import geopandas as gpd
import pytest
from shapely.geometry import box

import fancymaps
from fancymaps.map.popup import popup_script, with_popup_script

sync_api = pytest.importorskip("playwright.sync_api")
PROPS = {"name": "Kendall", "rent": 2400, "people": 500, "temp": 12.5}


def table() -> gpd.GeoDataFrame:
    n = 100
    return gpd.GeoDataFrame({"name": ["a"] * n, "rent": [1000 + 20 * i for i in range(n)], "people": list(range(0, 1000, 10)),
                             "temp": [i / 4 for i in range(n)]}, geometry=[box(0, 0, 1, 1)] * n, crs=4326)


def popups() -> dict:
    base = dict(title_column="name", subtitle="Cambridge", hero="rent", tiles=["people"], labels={"rent": "Rent", "people": "People"},
                groups={"Weather": "temp"})
    own = fancymaps.Popup(**base).section("note", "function(c){return '<p class=note>'+c.value('temp')+' C</p>';}", position=1)
    styled = fancymaps.Popup(style={"--cp-head": "rgb(10, 20, 30)", "--cp-width": "300px"}, css_class="mine", expanded=True, **base)
    whole = fancymaps.Popup().whole_card("function(c){return '<h3>'+c.row.name+'</h3>';}")
    return {k: p.fit(table()) for k, p in {"options": fancymaps.Popup(**base), "section": own, "style": styled, "card": whole}.items()}


@pytest.fixture(scope="module")
def page():
    with sync_api.sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 520, "height": 620})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        makes = ",".join(f"{k}:{v.js()}" for k, v in popups().items())
        page.set_content(f"<!doctype html><meta charset=utf-8><body><div id=out></div><script>{popup_script()}</script><script>window.made={{{makes}}};</script>")
        yield page
        assert errors == []
        browser.close()


def show(page, name: str) -> str:
    page.evaluate("([n, p]) => { document.getElementById('out').innerHTML = made[n](p); }", [name, PROPS])
    out = os.environ.get("FANCYMAPS_SHOTS")
    if out:
        page.screenshot(path=str(Path(out) / f"popup_{name}.png"))
    return page.inner_text("#out")


def test_options(page):
    text = show(page, "options")
    assert "Kendall" in text and "RENT" in text and "Higher than 71% of all" in text and "Show all 3 statistics" in text
    page.click(".cpBtn")
    assert "Hide all 3 statistics" in page.inner_text("#out") and "WEATHER" in page.inner_text("#out")


def test_own_section_comes_where_asked(page):
    show(page, "section")
    assert page.evaluate("document.querySelector('.fmd').children[1].className") == "note"


def test_style(page):
    show(page, "style")
    assert page.evaluate("getComputedStyle(document.querySelector('.cpHead')).backgroundColor") == "rgb(10, 20, 30)"
    assert page.evaluate("document.querySelector('.fmd.mine').offsetWidth") == 300
    assert page.is_visible(".cpTableWrap")


def test_whole_card(page):
    assert show(page, "card") == "Kendall"
    assert page.query_selector(".cpHead") is None


def test_page_gets_the_script_only_when_used():
    plain = "<head></head><script>x</script>"
    assert with_popup_script(plain) == plain
    assert "P.kit = {}" in with_popup_script("<head></head><script>" + fancymaps.Popup().js() + "</script>")


def test_hierarchy_map_takes_a_popup(tmp_path):
    from geohierarchy.core import GeoHierarchy

    from fancymaps.map.hierarchy import HierarchyMap

    gh = GeoHierarchy(crs=4326)
    gh.add_level("areas", table().reset_index().rename(columns={"index": "id"}), id_col="id")
    hmap = HierarchyMap(gh, levels=["areas"], tiles_dir=str(tmp_path / "tiles"))
    hmap.configure_level("areas", popup_js=fancymaps.Popup(columns=["rent"], tiles=["people"]))
    assert hmap._layers["areas"].popup_fields == ["rent", "people"]
    hmap.build()
    page = Path(hmap.save_maplibre(str(tmp_path / "map.html"))).read_text(encoding="utf-8")
    assert "P.kit = {}" in page and "FancyMaps.popup.kit.render(properties" in page


def test_card_shell_fits_the_open_card(page):
    """``fit()`` moves the open card into view, and does nothing when none is open."""
    moved = page.evaluate("""async () => {
      const moves = [], card = document.createElement('div'); card.style.cssText = 'position:fixed;left:-200px;top:100px;width:100px;height:50px';
      document.body.appendChild(card);
      window.maplibregl = {Popup: class { setLngLat() { return this; } setHTML() { return this; } addTo() { return this; } on() {} remove() {} getElement() { return card; } }};
      const shell = FancyMaps.popup.kit.cardShell({map: () => ({panBy: (d) => moves.push(d)}), className: 'a', body: 'b', css: '', styleId: 's', avoid: 'none', mobile: 'phone'});
      const frame = () => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
      shell.fit(); await frame(); const before = moves.length;
      shell.show([0, 0], ''); await frame(); const shown = moves.length; shell.fit(); await frame();
      card.remove(); return [before, shown, moves.length];
    }""")
    assert moved == [0, 1, 2]


def test_feature_filter_reaches_the_style(tmp_path):
    """A level's filter is written in its MapLibre layer."""
    from geohierarchy.core import GeoHierarchy

    from fancymaps.map.hierarchy import HierarchyMap
    from fancymaps.map.maplibre import MapLibreHierarchyMap

    gh = GeoHierarchy(crs=4326)
    gh.add_level("areas", table(), id_col=table().columns[0])
    for wanted in (None, ["has", "population"]):
        hmap = HierarchyMap(gh, levels=["areas"], tiles_dir=str(tmp_path / "tiles")).configure_level("areas", feature_filter=wanted)
        layer, = MapLibreHierarchyMap(hmap)._sources_and_layers("tiles")[1]
        assert layer.get("filter") == wanted
