from __future__ import annotations

import argparse

from . import __version__
from .modules import discover


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="openlabmanager")
    ap.add_argument("--version", action="version", version=f"openlabmanager {__version__}")
    sub = ap.add_subparsers(dest="cmd")
    sub.add_parser("modules", help="list installed modules")
    a = ap.parse_args(argv)
    if a.cmd == "modules":
        mods = discover()
        for m in mods:
            print(f"{m.entry_point}: " + (f"{m.module.name} {m.module.version}" if m.module else f"FAILED ({m.error})"))
        if not mods:
            print("no modules installed")
        return 0
    ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
