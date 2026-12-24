"""Semantic-change detection + health gate for scheduled ingest (Phase 4).

Every feed run rewrites timestamps (generated_at_utc, fetched_at_utc,
updated_at_utc) and HTTP telemetry counters, so a literal git diff is
non-empty on every run. This module compares the working-tree data/
files against a git ref after stripping volatile fields, so workflows
commit only when packets, health, or prior state actually changed.

    python -m src.semantic_diff data/ai_cyber data/ai_biopharma \
        data/ai_energy data/ai_infra data/state
    # prints SEMANTIC_CHANGE=true|false; also appends
    # semantic_change=<bool> to $GITHUB_OUTPUT when set.

Health gate (run AFTER committing state, so a red run never loses it):

    python -m src.semantic_diff --health-gate
    # exit 1 if any feed failed beyond the documented expected
    # fallbacks: eia_860m DEGRADED (bot wall, index-only) and biorxiv
    # partial category failure (some categories scanned OK).
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RADAR_DIRS = ("ai_cyber", "ai_biopharma", "ai_energy", "ai_infra")

# Volatile fields that change every run without meaning anything changed.
VOLATILE_KEYS = {"generated_at_utc", "fetched_at_utc", "updated_at_utc",
                 "http_telemetry"}


def normalize(value):
    """Recursively strip volatile timestamp/telemetry fields."""
    if isinstance(value, dict):
        return {k: normalize(v) for k, v in sorted(value.items())
                if k not in VOLATILE_KEYS}
    if isinstance(value, list):
        return [normalize(v) for v in value]
    return value


def normalize_text(name: str, text: str):
    """Canonical semantic form of one data file's contents."""
    if name.endswith(".json"):
        return normalize(json.loads(text))
    if name.endswith(".jsonl"):
        return [normalize(json.loads(line))
                for line in text.splitlines() if line.strip()]
    if name.endswith(".md"):
        return [line for line in text.splitlines()
                if not line.startswith("Generated:")]
    return text


def semantic_equal(name: str, before: str | None, after: str | None) -> bool:
    if before is None or after is None:
        return before is after
    try:
        return normalize_text(name, before) == normalize_text(name, after)
    except (ValueError, json.JSONDecodeError):
        return before == after


def _git_show(ref: str, relpath: str, root: Path) -> str | None:
    proc = subprocess.run(
        ["git", "-C", str(root), "show", f"{ref}:{relpath}"],
        capture_output=True, text=True)
    return proc.stdout if proc.returncode == 0 else None


def semantic_change(paths: list[str], root: Path = ROOT,
                    ref: str = "HEAD") -> tuple[bool, list[str]]:
    """Compare working-tree files under paths against git ref."""
    changed: list[str] = []
    for entry in paths:
        base = root / entry
        files = sorted(p for p in base.rglob("*") if p.is_file()) \
            if base.is_dir() else [base]
        for path in files:
            rel = path.relative_to(root).as_posix()
            after = path.read_text(encoding="utf-8", errors="ignore")
            before = _git_show(ref, rel, root)
            if not semantic_equal(path.name, before, after):
                changed.append(rel)
    return bool(changed), changed


def unexpected_failures(health_by_radar: dict) -> list[dict]:
    """Feeds failed beyond documented expected fallbacks.

    Expected: eia_860m DEGRADED (xlsx bot wall; index detection only)
    and biorxiv partial failure (at least one category scanned OK, so
    papers_scanned > 0). Everything else is unexpected.
    """
    unexpected = []
    for radar, health in sorted(health_by_radar.items()):
        detail = health.get("feed_detail", {})
        for failure in health.get("feeds_failed", []):
            feed, error = failure.get("feed", ""), failure.get("error", "")
            if feed == "eia_860m" and error.startswith("DEGRADED"):
                continue
            if feed == "biorxiv" and \
                    detail.get("biorxiv", {}).get("papers_scanned", 0) > 0:
                continue
            unexpected.append({"radar": radar, "feed": feed,
                               "error": error})
    return unexpected


def load_health(root: Path = ROOT) -> dict:
    health = {}
    for dirname in RADAR_DIRS:
        path = root / "data" / dirname / "latest_snapshot.json"
        if path.exists():
            snapshot = json.loads(path.read_text(encoding="utf-8"))
            health[snapshot.get("radar", dirname)] = snapshot.get(
                "health", {})
    return health


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="*",
                        help="data paths to compare against git HEAD")
    parser.add_argument("--health-gate", action="store_true",
                        help="exit 1 on unexpected feed failures")
    parser.add_argument("--root", default=str(ROOT))
    args = parser.parse_args(argv)
    root = Path(args.root)

    if args.health_gate:
        unexpected = unexpected_failures(load_health(root))
        if unexpected:
            print("HEALTH_GATE=FAIL unexpected feed failures:")
            for item in unexpected:
                print(f"  {item['radar']} {item['feed']}: {item['error']}")
            return 1
        print("HEALTH_GATE=PASS (only documented expected fallbacks, "
              "if any)")
        return 0

    paths = args.paths or [f"data/{d}" for d in RADAR_DIRS] + ["data/state"]
    changed, files = semantic_change(paths, root=root)
    print(f"SEMANTIC_CHANGE={'true' if changed else 'false'}")
    for rel in files:
        print(f"  changed: {rel}")
    output = os.environ.get("GITHUB_OUTPUT")
    if output:
        with open(output, "a", encoding="utf-8") as fh:
            fh.write(f"semantic_change={'true' if changed else 'false'}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
