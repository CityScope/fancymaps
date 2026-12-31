"""The dropdown lists drawn in the page instead of the native ones."""
import pytest

from fancymaps.basemap.maplibre import _custom_select_js
from fancymaps.panels.shared import PAGE_FILES, page_script

PAGE = """<!DOCTYPE html><body><label>Curve<select id="a"><option value="h">Headway</option><option value="m">Mode</option>
<option value="x" disabled>Off</option><option value="y" hidden>Hidden</option><optgroup label="More"><option value="s">Speed</option></optgroup></select></label>
<script>window.log = [];
for (const t of ['input', 'change']) document.addEventListener(t, (e) => log.push(t + ':' + e.target.value));</script>"""


def test_selects_is_a_page_file():
    assert "shared/selects.js" in PAGE_FILES
    assert "fm-sel-list" in page_script()


def test_list_replaces_native_popup():
    api = pytest.importorskip("playwright.sync_api")
    with api.sync_playwright() as p:
        try:
            browser = p.chromium.launch()
        except api.Error:
            pytest.skip("no browser")
        page = browser.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.set_content(PAGE)
        page.add_script_tag(content=page_script())
        page.evaluate("document.addEventListener('mousedown', (e) => { window.prevented = e.defaultPrevented; })")
        rows = page.locator(".fm-sel-list div")
        page.click("#a")
        assert page.evaluate("window.prevented") is not False
        assert rows.all_inner_texts() == ["Headway", "Mode", "Off", "More", "Speed"]
        rows.nth(2).click(force=True)   # disabled
        assert rows.count() == 5
        rows.nth(1).click()
        assert rows.count() == 0
        assert page.evaluate("log") == ["input:m", "change:m"]
        page.focus("#a")
        page.keyboard.press("Alt+ArrowDown")
        page.keyboard.type("sp")
        page.keyboard.press("Enter")
        assert page.input_value("#a") == "s"
        page.keyboard.press("Space")
        page.keyboard.press("ArrowUp")
        page.keyboard.press("Escape")
        assert rows.count() == 0 and page.input_value("#a") == "s"
        page.click("#a")
        page.mouse.click(600, 500)
        assert rows.count() == 0 and not errors
        browser.close()


def test_dropdown_box_opens_its_list_and_no_window():
    api = pytest.importorskip("playwright.sync_api")
    with api.sync_playwright() as p:
        try:
            browser = p.chromium.launch()
        except api.Error:
            pytest.skip("no browser")
        context = browser.new_context()
        page = context.new_page()
        page.set_content('<body><label>Curve<select id="a"><option>Headway</option><option>Mode</option></select></label>' + _custom_select_js())
        page.click(".__csel-btn")
        assert page.locator(".__csel-list.__csel-open .__csel-item").count() == 2
        assert len(context.pages) == 1
        browser.close()
