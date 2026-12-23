"""Phase 1 brief builder: buy-zone status per radar from config.

Offline by default (no prices -> NO DATA rows, never guessed). Pass
--fetch-prices to pull latest closes via yfinance. Feed ingestion
workflows land in Phase 4; snapshots commit to main for review.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import yaml

from src.core.price_alerts import evaluate_watchlist, fetch_latest_closes

ROOT = Path(__file__).resolve().parent.parent


def load_watchlists(path: Path = ROOT / "config" / "watchlists.yaml") -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))["radars"]


def build_brief(fetch_prices: bool = False) -> dict:
    radars = load_watchlists()
    all_tickers = sorted({t for r in radars.values() for t in r["buy_zones"]})
    closes = fetch_latest_closes(all_tickers) if fetch_prices else {}
    return {
        radar: evaluate_watchlist(cfg["buy_zones"], closes)
        for radar, cfg in radars.items()
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch-prices", action="store_true")
    args = parser.parse_args()
    print(json.dumps(build_brief(args.fetch_prices), indent=2))


if __name__ == "__main__":
    main()
