"""The browser functions of ``frontend/shared``: global functions that fancymaps' panels and other maps' own scripts call."""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path
from typing import Tuple

SHARED = Path(__file__).resolve().parents[1] / "frontend" / "shared"
PAGE_FILES = ("shared/phone.js", "phone.js", "shared/bar.js", "shared/dark.js", "shared/symbolsize.js", "shared/uisize.js", "shared/credits.js", "shared/selects.js")   #: phone layout, control bar, dark mode, size of the labels, size of the panel text, credits and dropdown lists of every page, in load order


@lru_cache(maxsize=None)
def shared_parts(name: str) -> Tuple[str, ...]:
    """The parts of ``frontend/shared/<name>.js``, for a page that places each among its own code.

    Args:
        name: File name without ``.js``.

    Returns:
        The code of each part.
    """
    return tuple(re.split(r"^//__PART \d+\n", (SHARED / f"{name}.js").read_text(encoding="utf-8"), flags=re.M)[1:])


def page_script() -> str:
    """The scripts of every page (:data:`PAGE_FILES`), for a page without panels.

    Returns:
        JavaScript.
    """
    return "".join((SHARED.parent / f).read_text(encoding="utf-8") for f in PAGE_FILES)


def expand(text: str) -> str:
    """A page's script with its ``//__FM__name#part`` lines replaced by the shared code.

    Args:
        text: The script.

    Returns:
        The whole script.
    """
    return re.sub(r"^//__FM__(\w+)#(\d+)\n", lambda m: shared_parts(m[1])[int(m[2])], text, flags=re.M)
