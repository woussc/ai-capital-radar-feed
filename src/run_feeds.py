"""Feed runner: AI Cyber + AI BioPharma (Phase 2), AI Energy +
AI Infra (Phase 3).

    python -m src.run_feeds --radar all --dry-run

--dry-run is a live fetch that writes snapshots/digest/state (the Phase 2
verification loop commits them); it differs from a normal run only in
that the shared DeltaStore seen-hash file is not marked. Per-feed failure
isolation: a failed feed lands in health.feeds_failed with its error and
its prior state is preserved — never a silent drop, never fabricated data.
Baseline: first run (no state.json) establishes prior state and emits no
deltas, except CISA KEV 30-day backfill.
"""
from __future__ import annotations

import argparse
import json
from datetime import date, datetime, timezone
from pathlib import Path

from src.core.delta_store import DeltaStore
from src.core.http_client import HttpClient
from src.core.names import load_entity_map, load_sources
from src.core.snapshot import ROOT, load_state, write_outputs
from src.feeds import ai_biopharma, ai_cyber, ai_energy, ai_infra

RADARS = ("ai_cybersecurity", "ai_biopharma",
          "ai_energy_grid", "ai_infrastructure")
RADAR_ALIASES = {"ai_cyber": "ai_cybersecurity",
                 "ai_energy": "ai_energy_grid",
                 "ai_infra": "ai_infrastructure"}


def _run_feed(name, fn, health, packets, new_state):
    try:
        result = fn()
    except Exception as exc:
        health["feeds_failed"].append({"feed": name, "error": str(exc)})
        return
    packets.extend(result["packets"])
    new_state.update(result.get("state", {}))
    health.setdefault("feed_detail", {})[name] = result.get("detail", {})
    errors = result.get("errors") or []
    if errors:
        health["feeds_failed"].append(
            {"feed": name, "error": "; ".join(errors[:10]) +
             (f" (+{len(errors) - 10} more)" if len(errors) > 10 else "")})
    else:
        health["feeds_ok"].append(name)


def run_radar(radar: str, client: HttpClient, entities_all: dict,
              sources_cfg: dict, keywords, today: date,
              root: Path = ROOT) -> dict:
    prior = load_state(radar, root)
    baseline = prior is None
    prior = prior or {}
    fetched = datetime.now(timezone.utc).isoformat()
    health = {"feeds_ok": [], "feeds_failed": [], "http_429_count": 0}
    packets: list[dict] = []
    new_state: dict = dict(prior)
    src = sources_cfg.get("sources", {})

    if radar == "ai_cybersecurity":
        entities = entities_all["cyber"]
        _run_feed("cisa_kev", lambda: ai_cyber.fetch_kev(
            client, entities,
            prior_cve_ids=None if baseline else set(prior.get("kev_cve_ids", [])),
            today=today,
            backfill_days=src.get("cisa_kev", {}).get("backfill_days", 30),
            fetched_at_utc=fetched), health, packets, new_state)
        _run_feed("sec_8k_item105", lambda: ai_cyber.fetch_item_105(
            client, entities,
            prior_urls=None if baseline else set(prior.get("sec_item105_urls", [])),
            fetched_at_utc=fetched), health, packets, new_state)
        _run_feed("mitre_stix", lambda: ai_cyber.fetch_stix_release(
            client,
            prior_tag=None if baseline else prior.get("mitre_release_tag"),
            fetched_at_utc=fetched), health, packets, new_state)
        _run_feed("fedramp", lambda: ai_cyber.fetch_fedramp(
            client, entities,
            prior_products=None if baseline else prior.get("fedramp_products", {}),
            fetched_at_utc=fetched), health, packets, new_state)
    elif radar == "ai_biopharma":
        entities = entities_all["biopharma"]
        ct = src.get("clinicaltrials", {})
        _run_feed("clinicaltrials", lambda: ai_biopharma.fetch_clinicaltrials(
            client, entities,
            prior=None if baseline else prior.get("clinicaltrials", {}),
            page_size=ct.get("page_size", 1000),
            max_pages=ct.get("max_pages_per_sponsor", 3),
            fetched_at_utc=fetched), health, packets, new_state)
        of = src.get("openfda", {})
        _run_feed("openfda", lambda: ai_biopharma.fetch_openfda(
            client, entities,
            prior_seen=None if baseline else set(prior.get("openfda_seen", [])),
            today=today, lookback_days=of.get("lookback_days", 365),
            limit=of.get("limit", 100), fetched_at_utc=fetched),
            health, packets, new_state)
        br = src.get("biorxiv", {})
        _run_feed("biorxiv", lambda: ai_biopharma.fetch_biorxiv(
            client, entities, keywords=keywords,
            prior_seen=None if baseline else set(prior.get("biorxiv_seen", [])),
            today=today, lookback_days=br.get("lookback_days", 7),
            categories=tuple(br.get("categories", ["bioinformatics"])),
            max_pages=br.get("max_pages_per_category", 10),
            fetched_at_utc=fetched), health, packets, new_state)
        pm = src.get("pubmed", {})
        _run_feed("pubmed", lambda: ai_biopharma.fetch_pubmed(
            client, entities, keywords=keywords,
            prior_seen=None if baseline else set(prior.get("pubmed_seen", [])),
            today=today, lookback_days=pm.get("lookback_days", 30),
            retmax=pm.get("retmax", 100), fetched_at_utc=fetched),
            health, packets, new_state)
    elif radar == "ai_energy_grid":
        entities = entities_all["energy"]
        ferc = src.get("ferc_elibrary", {})
        _run_feed("ferc_elibrary", lambda: ai_energy.fetch_ferc(
            client, ferc.get("dockets", ["RM26-4", "EL25-49", "EL27-21"]),
            prior_accessions=None if baseline else set(
                prior.get("ferc_accessions", [])),
            today=today, backfill_days=ferc.get("backfill_days", 30),
            max_pages=ferc.get("max_pages_per_docket", 10),
            fetched_at_utc=fetched), health, packets, new_state)
        _run_feed("eia_860m", lambda: ai_energy.fetch_eia_860m(
            client,
            prior_latest=None if baseline else prior.get("eia_860m_latest"),
            today=today, fetched_at_utc=fetched),
            health, packets, new_state)
        _run_feed("nrc_smr", lambda: ai_energy.fetch_nrc(
            client, entities,
            prior_pages=None if baseline else prior.get("nrc_pages", {}),
            today=today, fetched_at_utc=fetched),
            health, packets, new_state)
        _run_feed("pjm_queue", lambda: ai_energy.fetch_pjm_queue(
            client, prior_state=None if baseline else prior.get("pjm_queue"),
            today=today, fetched_at_utc=fetched),
            health, packets, new_state)
        _run_feed("ercot_queue", lambda: ai_energy.fetch_ercot_queue(
            client,
            prior_state=None if baseline else prior.get("ercot_queue"),
            today=today, fetched_at_utc=fetched),
            health, packets, new_state)
    else:
        entities = entities_all["infra"]
        _run_feed("tsmc_revenue", lambda: ai_infra.fetch_tsmc_revenue(
            client,
            prior_accession=None if baseline else prior.get(
                "tsmc_revenue", {}).get("accession"),
            today=today, fetched_at_utc=fetched),
            health, packets, new_state)
        _run_feed("taiwan_mof", lambda: ai_infra.fetch_taiwan_mof(
            client,
            prior_period=None if baseline else prior.get(
                "taiwan_mof", {}).get("period"),
            today=today, fetched_at_utc=fetched),
            health, packets, new_state)
        _run_feed("gpu_prices", lambda: ai_infra.fetch_gpu_prices(
            client,
            prior_medians=None if baseline else prior.get(
                "gpu_price_medians"),
            today=today, fetched_at_utc=fetched),
            health, packets, new_state)
        _run_feed("edgar_infra", lambda: ai_infra.fetch_edgar_infra(
            client, entities,
            prior_state=None if baseline else prior,
            fetched_at_utc=fetched), health, packets, new_state)

    # Dedupe within run by delta_hash, stable order.
    seen_hashes, unique = set(), []
    for packet in packets:
        if packet["delta_hash"] not in seen_hashes:
            seen_hashes.add(packet["delta_hash"])
            unique.append(packet)
    health["http_429_count"] = client.telemetry.get("http_429_count", 0)
    health["http_telemetry"] = dict(client.telemetry)
    new_state["baseline_run"] = baseline
    new_state["updated_at_utc"] = fetched
    snapshot = write_outputs(radar, unique, health, new_state, root=root,
                             generated_at_utc=fetched)
    return snapshot


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--radar", default="all",
                        choices=["all", "ai_cyber", "ai_cybersecurity",
                                 "ai_biopharma", "ai_energy",
                                 "ai_energy_grid", "ai_infra",
                                 "ai_infrastructure"])
    parser.add_argument("--dry-run", action="store_true",
                        help="live fetch + write snapshots; do not mark "
                             "shared DeltaStore seen hashes")
    args = parser.parse_args()
    radars = list(RADARS) if args.radar == "all" else [
        RADAR_ALIASES.get(args.radar, args.radar)]
    entities_all = load_entity_map()
    sources_cfg = load_sources()
    keywords = sources_cfg.get("literature_keywords", [])
    client = HttpClient(timeout=120.0)
    store = DeltaStore(ROOT / "data" / "state" / "seen_hashes.json")
    summary = {}
    for radar in radars:
        snapshot = run_radar(radar, client, entities_all, sources_cfg,
                             keywords, date.today())
        packets = store.filter_new(snapshot["packets"])
        if not args.dry_run:
            store.mark_seen([p["delta_hash"] for p in packets])
        summary[radar] = {
            "baseline_run": snapshot["baseline_run"],
            "packet_count": snapshot["packet_count"],
            "health": snapshot["health"],
        }
    if not args.dry_run:
        store.save()
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
