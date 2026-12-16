"""Version declarations and the minimum Home Assistant version must agree across files."""

from __future__ import annotations

import json
from pathlib import Path
import tomllib

from custom_components.mcpguard.const import MIN_HA_VERSION, VERSION

ROOT = Path(__file__).resolve().parents[2]


def _json(path: str) -> dict:
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def test_release_version_is_consistent() -> None:
    manifest = _json("custom_components/mcpguard/manifest.json")
    package = _json("frontend/package.json")
    lock = _json("frontend/package-lock.json")
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    versions = {
        "const.VERSION": VERSION,
        "manifest.json": manifest["version"],
        "pyproject.toml": pyproject["project"]["version"],
        "frontend/package.json": package["version"],
        "frontend/package-lock.json": lock["version"],
        "frontend/package-lock.json packages['']": lock["packages"][""]["version"],
    }
    assert set(versions.values()) == {VERSION}, versions


def test_minimum_home_assistant_version_is_consistent() -> None:
    assert _json("hacs.json")["homeassistant"] == MIN_HA_VERSION
