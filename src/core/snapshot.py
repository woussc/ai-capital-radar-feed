"""Snapshot / digest / deltas writer + prior-state persistence.

Layout per radar (ai_cyber, ai_biopharma):
  data/<radar>/latest_snapshot.json  packets + health block
  data/<radar>/deltas.jsonl          append-only packet lines
  data/<radar>/latest_digest.md      human-readable summary
  data/<radar>/state.json            prior state for next run's diff
Baseline semantics: first run establishes state and emits no deltas,
except CISA KEV 30-day backfill (see ai_cyber.parse_kev).
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from src.core.alce_packet import validate_packet

ROOT = Path(__file__).resolve().parent.parent.parent
RADAR_DIRS = {"ai_cybersecurity": "ai_cyber", "ai_biopharma": "ai_biopharma",
              "ai_energy_grid": "ai_energy", "ai_infrastructure": "ai_infra"}


def radar_dir(radar: str, root: Path = ROOT) -> Path:
    return root / "data" / RADAR_DIRS.get(radar, radar)


def load_state(radar: str, root: Path = ROOT) -> dict | None:
    path = radar_dir(radar, root) / "state.json"
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def write_outputs(radar: str, packets: list[dict], health: dict,
                  state: dict, root: Path = ROOT,
                  generated_at_utc: str | None = None) -> dict:
    for packet in packets:
        validate_packet(packet)
        if set(packet) != {"radar", "source_type", "entity_ticker",
                           "event_date", "source_url", "verbatim_excerpt",
                           "delta_hash", "severity_hint", "fetched_at_utc"}:
            raise ValueError(f"packet is not strict 9-field ALCE: {sorted(packet)}")
    generated = generated_at_utc or datetime.now(timezone.utc).isoformat()
    out = radar_dir(radar, root)
    out.mkdir(parents=True, exist_ok=True)
    snapshot = {
        "radar": radar,
        "generated_at_utc": generated,
        "baseline_run": bool(state.get("baseline_run")),
        "health": health,
        "packet_count": len(packets),
        "packets": packets,
    }
    (out / "latest_snapshot.json").write_text(
        json.dumps(snapshot, indent=2) + "\n", encoding="utf-8")
    with (out / "deltas.jsonl").open("a", encoding="utf-8") as fh:
        for packet in packets:
            fh.write(json.dumps(packet) + "\n")
    # Compact: ClinicalTrials prior state can hold >10k study records.
    (out / "state.json").write_text(
        json.dumps(state, separators=(",", ":")) + "\n", encoding="utf-8")
    lines = [
        f"# {radar} — latest digest",
        "",
        f"Generated: {generated}",
        f"Baseline run: {snapshot['baseline_run']}",
        f"Packets: {len(packets)}",
        f"Feeds OK: {', '.join(health.get('feeds_ok', [])) or 'none'}",
        "Feeds failed: " + ("; ".join(
            f"{f['feed']} ({f['error']})" for f in health.get("feeds_failed", []))
            or "none"),
        f"HTTP 429 count: {health.get('http_429_count', 0)}",
        "",
    ]
    for packet in packets:
        lines += [
            f"## [{packet['severity_hint']}] {packet['entity_ticker']} — "
            f"{packet['source_type']} — {packet['event_date']}",
            "",
            packet["verbatim_excerpt"],
            "",
            packet["source_url"],
            "",
        ]
    if not packets:
        lines.append("No new deltas this run.")
        lines.append("")
    (out / "latest_digest.md").write_text("\n".join(lines), encoding="utf-8")
    return snapshot
