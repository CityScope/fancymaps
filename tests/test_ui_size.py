"""The slider of the panel text size."""
from fancymaps.panels.shared import PAGE_FILES, page_script


def test_ui_size_follows_symbol_size():
    at = PAGE_FILES.index("shared/symbolsize.js")
    assert PAGE_FILES[at + 1] == "shared/uisize.js"
    script = page_script()
    for part in ("uiSizeSlider", "fancymaps_ui_size", "--ui-k", "panels.size"):
        assert part in script
