"""``python -m fancymaps.i18n check <package> [--with other] [--page map.html]``."""
from __future__ import annotations

import argparse
from typing import Optional, Sequence

from .check import check, rendered


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Runs the check.

    Args:
        argv: Command line; ``sys.argv`` by default.

    Returns:
        1 when something is missing.
    """
    parser = argparse.ArgumentParser(prog="fancymaps.i18n")
    parser.add_argument("command", choices=["check"])
    parser.add_argument("package")
    parser.add_argument("--with", dest="others", action="append", default=[])
    parser.add_argument("--page", action="append", default=[])
    args = parser.parse_args(argv)
    found = check(args.package, args.others)
    for page in args.page:
        found[page] = rendered(page, args.others)
    for name, items in found.items():
        print(f"{name}: {len(items)}")
        for item in items:
            print(f"  {item}")
    print("OK" if not any(found.values()) else "FAILED")
    return int(any(found.values()))


if __name__ == "__main__":
    raise SystemExit(main())
