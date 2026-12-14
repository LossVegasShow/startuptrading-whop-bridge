"""Load and save the bible, the season state and the asset library."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from . import config


def read_json(path: Path, default: Any = None) -> Any:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(path)


def style() -> dict:
    return read_json(config.BIBLE / "style.json")


def cast() -> list[dict]:
    return read_json(config.BIBLE / "cast.json")["pets"]


def pet(pet_id: str) -> dict:
    for p in cast():
        if p["id"] == pet_id:
            return p
    raise KeyError(f"unknown pet: {pet_id}")


def show_bible_text() -> str:
    return (config.DOCS / "Show-Bible.md").read_text(encoding="utf-8")


def canon() -> dict:
    return read_json(config.CANON_FILE)


def save_canon(data: dict) -> None:
    write_json(config.CANON_FILE, data)


def library() -> dict:
    return read_json(config.LIBRARY_FILE, {"refs": {}, "sets": {}, "clips": []})


def save_library(data: dict) -> None:
    write_json(config.LIBRARY_FILE, data)
