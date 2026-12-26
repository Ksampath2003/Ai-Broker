"""Prints every database this project reads: python -m databases"""
from __future__ import annotations

import json
import sys
from importlib import import_module

from broker import config

from . import NAMES


def listing() -> list[dict]:
    abouts = {name: import_module(f"databases.{name}").ABOUT for name in NAMES}
    return [{"database": name, "name": about.name, "site": about.site, "gives": about.gives, "ask_with": about.ask,
             "shows_finished_lots": about.finished, "state": about.state, "note": about.off or about.sign_in}
            for name, about in abouts.items()]


if __name__ == "__main__":
    config.load_env()
    if "--json" in sys.argv:
        print(json.dumps(listing(), indent=1))
    else:
        for row in listing():
            print(f"{row['database']:<22} {row['state']:<28} {row['name']}: {row['gives']}")
        print("\nAsk one with: python -m databases.kbid silver eagle")
