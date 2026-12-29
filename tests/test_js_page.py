"""A page with 5,000 invented cells (temperature, rent, people) in a headless browser: the numbers on screen against numpy."""
import json
import os
from pathlib import Path

import numpy as np
import pytest

import fancymaps
from fancymaps import panels as P
from fancymaps.i18n import script
from fancymaps.sampling import decode, sample_table

sync_api = pytest.importorskip("playwright.sync_api")
FRONTEND = Path(fancymaps.__file__).parent / "frontend"
N = 5000


def data():
    rng = np.random.default_rng(3)
    lon, lat = rng.uniform(-71.21, -71.01, N), rng.uniform(42.27, 42.47, N)
    temp = 12 + 20 * (lat - 42.27) + rng.normal(0, 1, N)
    people = np.round(rng.gamma(2, 25, N))
    rent = 400 + 25 * temp + 1.5 * people + rng.normal(0, 60, N)
    return {"people": people, "temp": temp, "rent": rent}, lon, lat


def page_html() -> str:
    cols, lon, lat = data()
    table = sample_table(cols, "people", lon=lon, lat=lat, rows=N)
    towns = [{"id": f"t{i}", "name": f"Town {i:03d}", "parent": "Cambridge", "rent": 500 + (i * 37) % 300, "people": 100 * i, "lon": -71.11, "lat": 42.373} for i in range(60)]
    stats = P.StatsPanel([
        P.Distribution(["temp", "rent"], ["people"], labels={"temp": "Temperature", "rent": "Rent", "people": "People"}),
        P.Correlation(["rent"], ["temp", "people"], weight="people", control="people", count_columns=["people"], labels={"temp": "Temperature", "people": "People", "rent": "Rent"}),
        P.Ranking({"town": towns}, [{"key": "rent", "label": "Rent", "digits": 0}], size_column="people"),
    ], sample=table, open=True)
    controls = P.Controls(basemaps={"liberty": "Liberty"}, color_columns=[{"key": "temp", "label": "Temperature"}, {"key": "rent", "label": "Rent"}],
                          shapes=[{"key": "hex", "label": "Hexagons", "layers": ["h"]}], overlays=[{"key": "p", "label": "Parks", "layers": ["p"]}])
    legend = P.Legend()
    files = list(dict.fromkeys(stats.scripts() + controls.scripts() + legend.scripts() + ["popup.js"]))
    sources = [script(), *((FRONTEND / f).read_text(encoding="utf-8") for f in files)]
    scripts = "".join(f"<script>{s}</script>" for s in sources)
    boot = json.dumps([legend.payload(), stats.payload(), controls.payload()])
    return f"""<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><body style="margin:0;background:#e9eef2;height:100vh;position:relative;overflow:hidden">{scripts}
<script>
FancyMaps.sample.register('discomfort', {{inputs: ['temp'], label: 'Discomfort', params: {{ideal: {{value: 15, min: 5, max: 25, step: 1, label: 'Ideal temperature'}}}},
  compute: (c, p, n) => Array.from({{length: n}}, (_, i) => Math.abs(c.temp[i] - p.ideal))}});
window.made = FancyMaps.boot({{panels: {boot}}});
</script></body>"""


def open_tab(page, name: str) -> None:
    page.eval_on_selector(".fm-stats-window", "e => { e.scrollTop = 0; }")
    page.click(f"[data-tab={name}]")


def shots(page, name: str) -> None:
    out = os.environ.get("FANCYMAPS_SHOTS")
    if out:
        page.screenshot(path=str(Path(out) / name))


@pytest.fixture(scope="module")
def page(tmp_path_factory):
    html = tmp_path_factory.mktemp("page") / "page.html"
    html.write_text(page_html())
    with sync_api.sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 860})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: m.type == "error" and errors.append(m.text))
        page.goto(html.as_uri())
        page.wait_for_timeout(300)
        page.errors = errors
        yield page
        assert not errors, errors
        browser.close()


def arrays():
    cols, lon, lat = data()
    t = sample_table(cols, "people", lon=lon, lat=lat, rows=N)
    return {k: decode(v).astype(float) for k, v in t["columns"].items()}, decode(t["lon"]).astype(float), decode(t["lat"]).astype(float)


def wq(x, w, q):
    o = np.argsort(x, kind="stable")
    return x[o][np.searchsorted(np.cumsum(w[o]), q * w.sum())]


def wcorr(a, b, w):
    cov = np.cov(np.vstack([a, b]), aweights=w)
    return cov[0, 1] / np.sqrt(cov[0, 0] * cov[1, 1])


def test_distribution_numbers(page):
    c, *_ = arrays()
    w, t = c["people"], c["temp"]
    lo, hi = wq(t, w, 0.02), wq(t, w, 0.98)
    step = min(s for s in (0.5, 1, 2, 5, 10) if np.ceil(hi / s) - np.floor(lo / s) <= 11)
    edges = np.arange(np.floor(lo / step), np.ceil(hi / step) + 1) * step
    n = len(edges) - 1
    k = np.clip(np.searchsorted(edges, t, side="right") - 1, 0, n - 1)
    expect = np.bincount(k, w, n)
    got = page.eval_on_selector_all("[data-bin]", "n => n.map(e => [+e.dataset.bin, +e.dataset.sum])")
    assert len(got) == n
    for i, s in got:
        assert s == pytest.approx(expect[i], abs=0.5)
    level = page.inner_text("[data-role=level]")
    assert float(level) == pytest.approx(np.average(t, weights=w), abs=0.06)
    shots(page, "fm_panels.png")


def test_computed_column_and_slider(page):
    c, *_ = arrays()
    for ideal in (15, 20):
        page.eval_on_selector("[data-param='discomfort.ideal']", f"e => {{e.value = {ideal}; e.dispatchEvent(new Event('input', {{bubbles: true}}));}}")
        got = page.evaluate("FancyMaps.math.mean(FancyMaps.sample.column('discomfort'), FancyMaps.sample.weight())")
        assert got == pytest.approx(np.average(np.abs(c["temp"] - ideal), weights=c["people"]), rel=1e-6)
    page.select_option(".fm-distribution [data-role=by]", "discomfort")
    page.select_option(".fm-distribution [data-role=view]", "curve")
    page.select_option(".fm-distribution [data-role=compare]", "view")
    assert page.locator(".fm-distribution svg polyline").count() == 2
    shots(page, "fm_panels_curve.png")


def test_view_scope(page):
    c, lon, lat = arrays()
    box = [-71.16, 42.32, -71.06, 42.42]
    n = page.evaluate(f"(FancyMaps.sample.setView({box}), FancyMaps.sample.rows('view').length)")
    assert n == int(((lon.astype(float) >= box[0]) & (lon <= box[2]) & (lat >= box[1]) & (lat <= box[3])).sum())


def test_correlation_numbers(page):
    c, *_ = arrays()
    w = c["people"]
    open_tab(page, "correlation")
    page.wait_for_timeout(100)
    got = dict(page.eval_on_selector_all("[data-cor]", "n => n.map(e => [e.dataset.cor, +e.dataset.value])"))
    for name in ("temp", "people"):
        assert got[name] == pytest.approx(wcorr(c["rent"], c[name], w), abs=1e-6)
    page.select_option(".fm-correlation [data-role=measure]", "partial")
    got = dict(page.eval_on_selector_all("[data-cor]", "n => n.map(e => [e.dataset.cor, +e.dataset.value])"))
    r = lambda a, b: wcorr(c[a], c[b], w)   # noqa: E731
    expect = (r("rent", "temp") - r("rent", "people") * r("temp", "people")) / np.sqrt((1 - r("rent", "people") ** 2) * (1 - r("temp", "people") ** 2))
    assert got["temp"] == pytest.approx(expect, abs=1e-6)
    shots(page, "fm_panels_correlation.png")


def test_ranking(page):
    open_tab(page, "ranking")
    page.wait_for_timeout(100)
    first = page.locator(".fm-ranking [data-value]").first
    rents = [500 + (i * 37) % 300 for i in range(60)]
    assert float(first.get_attribute("data-value")) == max(rents)
    page.fill(".fm-ranking [data-role=min]", "3000")
    page.locator(".fm-ranking [data-role=min]").dispatch_event("change")
    assert float(page.locator(".fm-ranking [data-value]").first.get_attribute("data-value")) == max(rents[30:])
    page.fill(".fm-ranking [data-role=search]", "Town 042")
    page.press(".fm-ranking [data-role=search]", "Enter")
    page.evaluate("window.went = null; FancyMaps.on('goto', (e) => { window.went = e.row.id; }); 0")
    page.locator(".fm-ranking [data-id=t42]").click()
    page.click("[data-role=go]")
    assert page.evaluate("window.went") == "t42"
    page.click("[data-role=dir]")
    assert page.locator(".fm-ranking [data-value]").first.get_attribute("data-value") == str(min(rents[30:]))
    shots(page, "fm_panels_ranking.png")


def test_controls_legend_popup_i18n(page):
    page.click(".fm-controls .fm-btn")
    page.select_option(".fm-controls [data-role=color]", "rent")
    page.wait_for_timeout(100)
    assert "Rent" in page.inner_text(".fm-legend-box")
    open_tab(page, "distribution")
    page.evaluate("FancyMaps.popup.show(null, null, {title: 'Cell', figure: 12.3, rows: [['People', 120], ['Rent', 815]]})")
    assert "Cell" in page.inner_text(".fm-sheet")
    shots(page, "fm_panels_controls.png")
    page.evaluate("FancyMaps.popup.close()")


def test_languages_and_no_untranslated_text(page):
    from fancymaps.i18n.check import MARKS, untranslated
    from fancymaps.i18n import tables

    data = ["Temperature", "Rent", "People", "Discomfort", "Ideal temperature", "Hexagons", "Parks", "Liberty", "Town", "Cambridge", "Region", "Level"]
    page.select_option(".fm-distribution [data-role=view]", "histogram")
    page.evaluate("FancyMaps.i18n.set('es')")
    assert "Distribuir por" in page.inner_text(".fm-stats-window")
    marked = {k: MARKS[0] + v["en"] + MARKS[1] for k, v in tables().items()}
    for tab in ("distribution", "correlation", "ranking"):
        open_tab(page, tab)
        page.evaluate("(m) => FancyMaps.i18n.use('xx', m)", marked)
        page.wait_for_timeout(100)
        shown = page.evaluate("FancyMaps.i18n.shown(document.body)")
        assert untranslated(shown, data + ["town"]) == [], tab
    page.evaluate("FancyMaps.i18n.use('en', {})")


def test_store_is_read_in_the_browser(page, tmp_path):
    h3 = pytest.importorskip("h3")
    from fancymaps.sampling import build, h3_parent, rank_key

    ids = np.array([int(c, 16) for c in h3.grid_disk(h3.latlng_to_cell(42.373, -71.11, 9), 30)], np.uint64)
    people = np.random.default_rng(5).gamma(2, 20, len(ids))
    temp = np.random.default_rng(6).normal(15, 3, len(ids))
    un, inv = np.unique(h3_parent(ids, 7), return_inverse=True)
    build(tmp_path, ids, people, rank_key([temp]), None, [("h3_7", inv)], {"h3_7": [format(int(x), "x") for x in un]}, {"temp": temp},
          tile_res=5, tol=0.5, extra_groups={"data": {"temp": temp.astype(np.float32)}}, implicit=["h3_7"])
    files = {f.name: list(f.read_bytes()) for f in tmp_path.iterdir()}
    got = page.evaluate("""async (files) => {
        const db = new SampleDB('s/', {fetch: async (u) => new Response(new Uint8Array(files[u.slice(2)]))});
        await db.open();
        await FancyMaps.sample.loadStore(db, {level: 'h3_7', groups: ['data']});
        const s = FancyMaps.sample;
        return [FancyMaps.math.sum(s.weight()), FancyMaps.math.mean(s.column('temp'), s.weight()), s.size()];
    }""", files)
    assert got[0] == pytest.approx(people.sum(), rel=1e-3)
    assert got[1] == pytest.approx(np.average(temp, weights=people), abs=0.5)
    assert got[2] < len(ids)


def test_compare_shows_two_bars(page):
    page.reload()   # the store test replaced the sample
    page.wait_for_timeout(300)
    page.evaluate("FancyMaps.sample.setScope('all'); 0")
    open_tab(page, "correlation")
    page.select_option("[data-body=correlation] [data-role=measure]", "r")
    page.select_option("[data-body=correlation] [data-role=compare]", "all")
    assert page.locator("[data-body=correlation] [data-other]").count() > 0


def test_ranking_per_divides_additive_columns(page):
    got = page.evaluate("""() => { const r = new FancyMaps.Ranking({levels: {a: []}, column: 'x', columns: [{key: 'x', additive: true}],
        per: [{key: 'k', column: 'people', scale: 1000}], defaultPer: 'k'}); return r.value({x: 50, people: 2000}); }""")
    assert got == 25


def test_a_page_can_give_its_own_wording_selectors_and_info(page):
    got = page.evaluate("""() => {
      FancyMaps.i18n.set('en'); const host = document.createElement('div'); document.body.appendChild(host);
      const s = new FancyMaps.StatsPanel({name: 'stats', tabs: [], texts: {en: {'cor.range': '{lo} to {hi}'}}, scopes: [{key: 'metro', label: 'Metro'}],
        selectors: [{key: 'scenario', label: 'Scenario', options: [{key: 'base', label: 'Base'}]}]});
      const header = s.header(), range = FancyMaps.t('cor.range', {lo: 1, hi: 2});
      const c = new FancyMaps.Correlation({targets: ['a'], columns: [], info: {a: 'About a'}, compareToggle: true});
      const out = [range, header.includes('Metro'), header.includes('data-selector="scenario"'), c.info('a').includes('About a'), c.compareSelect('x', '').includes('disabled')];
      host.remove();
      return out;
    }""")
    assert got == ["1 to 2", True, True, True, True]


def test_a_phone_shows_one_window_at_a_time(page):
    for width, both in ((390, False), (1200, True)):
        other = page.context.browser.new_page(viewport={"width": width, "height": 800})
        other.set_content(page_html())

        def seen(q: str, page=other) -> bool:
            return page.evaluate("q => document.querySelector(q).style.display !== 'none'", q)

        other.evaluate("document.querySelector('.fm-controls [data-role=button]').click()")
        assert seen(".fm-controls-box") and seen(".fm-stats-window") is both
        if not both:
            other.evaluate("document.querySelector('.fm-stats [data-role=button]').click()")
            assert seen(".fm-stats-window") and not seen(".fm-controls-box")
        other.close()


@pytest.mark.parametrize("size", [(390, 844), (844, 390)])
def test_windows_are_sheets_on_a_phone(page, size):
    context = page.context.browser.new_context(viewport={"width": size[0], "height": size[1]}, screen={"width": size[0], "height": size[1]},
                                               is_mobile=True, has_touch=True, user_agent="Mozilla/5.0 (iPhone) Mobile")
    phone = context.new_page()
    phone.set_content(page_html())
    box = phone.locator(".fm-stats-window").bounding_box()
    assert box["x"] == 0 and round(box["y"] + box["height"]) == size[1]
    assert phone.evaluate("document.documentElement.scrollWidth <= innerWidth")
    if size[0] < size[1]:
        phone.locator(".fm-stats-window .fm-grip i").click()
        assert phone.locator(".fm-stats-window").bounding_box()["height"] > box["height"]
    phone.locator(".fm-stats-window .fm-grip button").click()
    assert not phone.locator(".fm-stats-window").is_visible()
    for button in phone.locator(".fm-btn").all():
        assert button.bounding_box()["width"] >= 44
    context.close()


def test_a_computer_has_no_phone_layout(page):
    assert not page.evaluate("document.documentElement.classList.contains('fm-phone')")
    assert not page.locator(".fm-grip").first.is_visible()


@pytest.mark.parametrize(("lo", "hi", "labels"), [
    (0, 25502, ["0–5k", "5k–10k", "10k–15k", "15k–20k", "20k+"]), (0, 1, ["0–0.1", "0.1–0.2"]), (3.2, 47, ["0–5", "5–10"]),
    (1951, 2019, ["1,950–1,960", "1,960–1,970"]), (-3, 12, ["-4–-2", "-2–0"])])
def test_bins_have_round_edges(page, lo, hi, labels):
    got = page.evaluate("([lo, hi]) => { const x = Array.from({length: 101}, (_, i) => lo + (hi - lo) * i / 100); return __quantileBins(x, x.map(() => 1), 11).labels; }", [lo, hi])
    assert got[:len(labels)] == labels and len(got) <= 11


def test_bins_say_what_lies_beyond(page):
    got = page.evaluate("() => { const x = Array.from({length: 1000}, (_, i) => 20 + i / 50).concat([-500, 900]); return __quantileBins(x, x.map(() => 1), 11).labels; }")
    assert got[0].startswith("<") and got[-1].endswith("+")


def test_numbers_have_three_figures_at_most(page):
    got = page.evaluate("[118403, 1234.5, 999.6, 0.004237, 0, 25.04, 1.2e6, -45600, null].map((v) => FancyMaps.util.num(v))")
    assert got == ["118k", "1,230", "1,000", "0.00424", "0", "25", "1.2M", "-45.6k", "–"]


def test_ticks_of_a_log_axis_are_round(page):
    assert [round(float(np.exp(t))) for t in page.evaluate("__logTicks(Math.log(8), Math.log(1100), 4)")] == [10, 20, 50, 100, 200, 500, 1000]
