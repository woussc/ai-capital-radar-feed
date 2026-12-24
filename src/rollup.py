"""Sunday rollup: 7-day deltas + buy-zone proximity + feed health.

    python -m src.rollup                # fetch prices via yfinance
    python -m src.rollup --no-fetch-prices

Writes data/sunday_redteam/weekly_digest.md and weekly_snapshot.json.
Deterministic, zero LLM calls. Price-fetch failure is a health note
(NO DATA rows), never a crash and never a guessed price. Feed health
is the latest snapshot per radar (the only health history retained);
the delta window is the trailing --days from each radar's
deltas.jsonl, keyed on fetched_at_utc.
"""
from __future__ import annotations

import argparse
import json
import math
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

from src.build_briefs import load_watchlists
from src.core.price_alerts import (ABOVE, IN_ZONE, NEAR_ZONE, evaluate,
                                   fetch_latest_closes)
from src.core.snapshot import ROOT
from src.semantic_diff import RADAR_DIRS, unexpected_failures


def load_deltas(root: Path, since: datetime) -> tuple[list[dict], int]:
    """Packets fetched at/after `since`, plus duplicate-hash count."""
    packets, seen, duplicates = [], set(), 0
    for dirname in RADAR_DIRS:
        path = root / "data" / dirname / "deltas.jsonl"
        if not path.exists():
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            packet = json.loads(line)
            fetched = datetime.fromisoformat(
                str(packet["fetched_at_utc"]).replace("Z", "+00:00"))
            if fetched < since:
                continue
            if packet["delta_hash"] in seen:
                duplicates += 1
                continue
            seen.add(packet["delta_hash"])
            packets.append(packet)
    packets.sort(key=lambda p: (p["fetched_at_utc"], p["radar"],
                                p["entity_ticker"]))
    return packets, duplicates


def buy_zone_rows(watchlists: dict, closes: dict) -> list[dict]:
    """One row per unique priority ticker (30; ETN/MSFT shared)."""
    zones: dict[str, dict] = {}
    for radar, cfg in watchlists.items():
        for ticker, target in cfg["buy_zones"].items():
            zones.setdefault(ticker, {"target": target, "radars": []})
            zones[ticker]["radars"].append(radar)
    rows = []
    for ticker in sorted(zones):
        close = closes.get(ticker)
        row = {"ticker": ticker, "radars": sorted(zones[ticker]["radars"])}
        if close is None or not math.isfinite(close):
            row.update({"close": None, "target": zones[ticker]["target"],
                        "status": "NO DATA", "distance_pct": None})
        else:
            row.update(evaluate(close, zones[ticker]["target"]))
        rows.append(row)
    order = {IN_ZONE: 0, NEAR_ZONE: 1, ABOVE: 2, "NO DATA": 3}
    rows.sort(key=lambda r: (order[r["status"]],
                             r["distance_pct"] if r["distance_pct"]
                             is not None else 0, r["ticker"]))
    return rows


def load_health(root: Path) -> dict:
    health = {}
    for dirname in RADAR_DIRS:
        path = root / "data" / dirname / "latest_snapshot.json"
        if path.exists():
            snapshot = json.loads(path.read_text(encoding="utf-8"))
            health[snapshot.get("radar", dirname)] = snapshot.get(
                "health", {})
    return health


def build_rollup(root: Path = ROOT, days: int = 7,
                 closes: dict | None = None,
                 now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    since = now - timedelta(days=days)
    packets, duplicates = load_deltas(root, since)
    watchlists = load_watchlists(root / "config" / "watchlists.yaml")
    price_note = None
    if closes is None:
        tickers = sorted({t for cfg in watchlists.values()
                          for t in cfg["buy_zones"]})
        try:
            closes = fetch_latest_closes(tickers)
        except Exception as exc:  # yfinance down: health note, NO DATA
            closes, price_note = {}, f"price fetch failed: {exc}"
    rows = buy_zone_rows(watchlists, closes)
    health = load_health(root)
    return {
        "generated_at_utc": now.isoformat(),
        "window_days": days,
        "window_start_utc": since.isoformat(),
        "delta_count": len(packets),
        "duplicate_delta_hashes_in_window": duplicates,
        "deltas_by_radar": dict(sorted(Counter(
            p["radar"] for p in packets).items())),
        "deltas_by_source_type": dict(sorted(Counter(
            p["source_type"] for p in packets).items())),
        "deltas_by_severity": dict(sorted(Counter(
            p["severity_hint"] for p in packets).items())),
        "packets": packets,
        "buy_zone_rows": rows,
        "buy_zone_summary": dict(sorted(Counter(
            r["status"] for r in rows).items())),
        "price_health_note": price_note,
        "feed_health_latest_snapshot": health,
        "unexpected_feed_failures": unexpected_failures(health),
        "http_429_count_latest": sum(
            h.get("http_429_count", 0) for h in health.values()),
    }


def render_digest(rollup: dict) -> str:
    lines = [
        "# AI Capital Radar — Sunday rollup",
        "",
        f"Generated: {rollup['generated_at_utc']}",
        f"Window: last {rollup['window_days']} days "
        f"(from {rollup['window_start_utc']})",
        f"Deltas: {rollup['delta_count']} "
        f"(duplicate hashes in window: "
        f"{rollup['duplicate_delta_hashes_in_window']})",
        "",
        "## Deltas by radar / source / severity",
        "",
    ]
    for label, counts in (("Radar", rollup["deltas_by_radar"]),
                          ("Source", rollup["deltas_by_source_type"]),
                          ("Severity", rollup["deltas_by_severity"])):
        lines.append(f"- {label}: " + (", ".join(
            f"{k} {v}" for k, v in counts.items()) or "none"))
    lines += ["", "## Buy-zone proximity (30 priority tickers)", ""]
    if rollup["price_health_note"]:
        lines += [f"Price health: {rollup['price_health_note']}", ""]
    lines += ["| Ticker | Status | Close | Target | Distance % | Radars |",
              "|---|---|---|---|---|---|"]
    for row in rollup["buy_zone_rows"]:
        close = f"{row['close']:.2f}" if row["close"] is not None else "—"
        dist = (f"{row['distance_pct']:+.2f}"
                if row["distance_pct"] is not None else "—")
        lines.append(
            f"| {row['ticker']} | {row['status']} | {close} | "
            f"{row['target']:.2f} | {dist} | {', '.join(row['radars'])} |")
    lines += ["", "## Feed health (latest snapshot per radar)", "",
              f"HTTP 429 count (latest snapshots): "
              f"{rollup['http_429_count_latest']}", ""]
    for radar, health in sorted(
            rollup["feed_health_latest_snapshot"].items()):
        failed = "; ".join(f"{f['feed']} ({f['error']})"
                           for f in health.get("feeds_failed", []))
        lines.append(
            f"- {radar}: OK {', '.join(health.get('feeds_ok', [])) or 'none'}"
            f"; failed {failed or 'none'}; "
            f"429 {health.get('http_429_count', 0)}")
    unexpected = rollup["unexpected_feed_failures"]
    lines += ["", "Unexpected failures beyond documented fallbacks "
              "(eia_860m DEGRADED, biorxiv partial): "
              + ("; ".join(f"{u['radar']} {u['feed']}" for u in unexpected)
                 or "none"),
              "", "## Deltas in window", ""]
    for packet in rollup["packets"]:
        lines += [
            f"### [{packet['severity_hint']}] {packet['radar']} "
            f"{packet['entity_ticker']} — {packet['source_type']} — "
            f"{packet['event_date']}",
            "",
            packet["verbatim_excerpt"],
            "",
            packet["source_url"],
            "",
        ]
    if not rollup["packets"]:
        lines += ["No deltas in window.", ""]
    return "\n".join(lines)


def write_rollup(root: Path = ROOT, days: int = 7,
                 closes: dict | None = None,
                 now: datetime | None = None) -> dict:
    rollup = build_rollup(root=root, days=days, closes=closes, now=now)
    out = root / "data" / "sunday_redteam"
    out.mkdir(parents=True, exist_ok=True)
    (out / "weekly_snapshot.json").write_text(
        json.dumps(rollup, indent=2) + "\n", encoding="utf-8")
    (out / "weekly_digest.md").write_text(
        render_digest(rollup), encoding="utf-8")
    return rollup


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--days", type=int, default=7)
    parser.add_argument("--no-fetch-prices", action="store_true",
                        help="offline: NO DATA buy-zone rows")
    parser.add_argument("--root", default=str(ROOT))
    args = parser.parse_args()
    rollup = write_rollup(root=Path(args.root), days=args.days,
                          closes={} if args.no_fetch_prices else None)
    print(json.dumps({
        "delta_count": rollup["delta_count"],
        "duplicate_delta_hashes_in_window":
            rollup["duplicate_delta_hashes_in_window"],
        "buy_zone_summary": rollup["buy_zone_summary"],
        "unexpected_feed_failures": rollup["unexpected_feed_failures"],
    }, indent=2))


if __name__ == "__main__":
    main()
