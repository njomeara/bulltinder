"""Command line: ``python -m bulltinder load <folder> [--out DIR]``."""

from __future__ import annotations

import argparse
from datetime import date
from pathlib import Path

from .model import load_herd


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="bulltinder")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("load", help="Load HerdPlus exports and report what was found")
    p.add_argument("folder", type=Path, help="Folder holding the HerdPlus .xlsx exports")
    p.add_argument("--out", type=Path, help="Write the clean tables as CSV to this folder")
    p.add_argument("--breeding-start", type=date.fromisoformat,
                   help="Start of the breeding season, YYYY-MM-DD (default: next 20 April)")
    a = sub.add_parser("app", help="Open the breeding planner in your browser")
    a.add_argument("folder", nargs="?", default="", help="Folder holding the HerdPlus exports")
    args = parser.parse_args(argv)

    if args.command == "app":
        return run_app(args.folder)

    herd = load_herd(args.folder, breeding_start=args.breeding_start)
    print("Exports found:")
    for key, path in sorted(herd.sources.items()):
        print(f"  {key:18s} {path.name}")
    print()
    print(herd.summary())

    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
        tables = {
            "females": herd.females, "dairy_bulls": herd.dairy_bulls,
            "beef_bulls": herd.beef_bulls, "animals": herd.animals,
            "scc_tests": herd.scc_tests, "parentage": herd.parentage, "kpis": herd.kpis,
        }
        for name, df in tables.items():
            if not df.empty:
                df.to_csv(args.out / f"{name}.csv", index=False)
        print(f"\nWrote {len(tables)} tables to {args.out}")
    return 0


def run_app(folder: str = "") -> int:
    """Start the Streamlit planner."""
    import subprocess
    import sys

    app = Path(__file__).with_name("app.py")
    cmd = [sys.executable, "-m", "streamlit", "run", str(app), "--"]
    if folder:
        cmd += ["--folder", folder]
    return subprocess.call(cmd)


if __name__ == "__main__":
    raise SystemExit(main())
