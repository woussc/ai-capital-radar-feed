"""Normalized exact-name matching shared by Phase 2 feeds."""
from __future__ import annotations

import re
import unicodedata
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent.parent


def normalize_name(name: str) -> str:
    text = unicodedata.normalize("NFKD", str(name or ""))
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def load_entity_map(path: Path = ROOT / "config" / "entity_map.yaml") -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def load_sources(path: Path = ROOT / "config" / "sources.yaml") -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def exact_match_index(entities: dict, field: str) -> dict[str, str]:
    """{normalized source name: ticker} for exact-match fields."""
    index = {}
    for ticker, cfg in entities.items():
        for name in cfg.get(field, []):
            index.setdefault(normalize_name(name), ticker)
    return index


def contains_match(entities: dict, field: str, value: str) -> str | None:
    """Ticker whose mapped name appears inside `value` (normalized)."""
    haystack = f" {normalize_name(value)} "
    for ticker, cfg in entities.items():
        for name in cfg.get(field, []):
            if f" {normalize_name(name)} " in haystack or \
                    normalize_name(value).startswith(normalize_name(name)):
                return ticker
    return None
