"""Loads config.toml, your private overrides in data/private.toml, and the optional .env file."""
from __future__ import annotations

import os
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"


def load(private: Path | None = None) -> dict:
    cfg = tomllib.loads((ROOT / "config.toml").read_text())
    private = private or DATA / "private.toml"
    if private.exists():
        for section, values in tomllib.loads(private.read_text()).items():
            cfg.setdefault(section, {}).update(values)
    return cfg


def load_env(path: Path | None = None) -> None:
    """Minimal .env reader. Values already in the environment win."""
    path = path or ROOT / ".env"
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip("'\""))
