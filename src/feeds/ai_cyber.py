"""AI & Cybersecurity deterministic feeds (Phase 2).

CISA KEV (P0), SEC 8-K Item 1.05 (P0), MITRE ATT&CK STIX release-tag
change, FedRAMP provider authorization-status diff. P0 tagging is encoded
in source_type (cisa_kev_p0_candidate / sec_8k_item105_p0_candidate);
the strict 9-field ALCE schema is untouched. Parsers are pure and
fixture-testable; network goes through core.http_client.
"""
from __future__ import annotations

import json
from datetime import date, timedelta

from src.core.alce_packet import build_packet
from src.core.names import exact_match_index, normalize_name
from src.feeds.sec_edgar import fetch_submissions, fetch_ticker_ciks, parse_submissions

RADAR = "ai_cybersecurity"
KEV_URL = "https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json"
MITRE_RELEASE_URL = "https://api.github.com/repos/mitre-attack/attack-stix-data/releases/latest"
FEDRAMP_DATA_URL = ("https://raw.githubusercontent.com/FedRAMP/"
                    "marketplace-fedramp-gov-data/main/data.json")


def _get_json(client, url: str, label: str) -> dict:
    resp = client.get(url)
    if resp.status != 200:
        raise RuntimeError(f"{label}: HTTP {resp.status}")
    return json.loads(resp.body.decode("utf-8"))


# --- CISA KEV -------------------------------------------------------------
def parse_kev(payload: dict, entities: dict, prior_cve_ids=None,
              today: date | None = None, backfill_days: int = 30,
              fetched_at_utc: str | None = None):
    """Return (packets, current_cve_ids, matched_count).

    Baseline (prior_cve_ids is None): emit tracked-vendor entries with
    dateAdded within the last `backfill_days`; state still records the
    full catalogue so run 2 diffs cleanly. Later runs: emit tracked
    entries whose cveID was not in prior state.
    """
    index = exact_match_index(entities, "kev_vendor_names")
    today = today or date.today()
    cutoff = (today - timedelta(days=backfill_days)).isoformat()
    packets, current_ids, matched = [], [], 0
    for vuln in payload.get("vulnerabilities", []):
        cve = vuln.get("cveID", "")
        if cve:
            current_ids.append(cve)
        ticker = index.get(normalize_name(vuln.get("vendorProject", "")))
        if not ticker:
            continue
        matched += 1
        if prior_cve_ids is None:
            emit = str(vuln.get("dateAdded", "")) >= cutoff
        else:
            emit = cve not in prior_cve_ids
        if not emit:
            continue
        packets.append(build_packet(
            radar=RADAR, source_type="cisa_kev_p0_candidate",
            entity_ticker=ticker, event_date=vuln["dateAdded"],
            source_url=f"https://nvd.nist.gov/vuln/detail/{cve}",
            verbatim_excerpt=(
                f"{cve} {vuln.get('vendorProject','')} "
                f"{vuln.get('product','')}: {vuln.get('shortDescription','')} "
                f"Due date: {vuln.get('dueDate','')}"),
            severity_hint="high", fetched_at_utc=fetched_at_utc))
    return packets, sorted(current_ids), matched


def fetch_kev(client, entities, prior_cve_ids=None, today=None,
              backfill_days=30, fetched_at_utc=None, url=KEV_URL):
    payload = _get_json(client, url, "CISA KEV")
    packets, ids, matched = parse_kev(
        payload, entities, prior_cve_ids, today, backfill_days, fetched_at_utc)
    return {"packets": packets, "state": {"kev_cve_ids": ids},
            "detail": {"catalog_version": payload.get("catalogVersion"),
                       "catalog_count": payload.get("count"),
                       "tracked_vendor_entries": matched}}


# --- SEC 8-K Item 1.05 ------------------------------------------------------
def is_item_105(items: str) -> bool:
    return "1.05" in [part.strip() for part in str(items or "").split(",")]


def filter_item_105(payload: dict, ticker: str,
                    fetched_at_utc: str | None = None) -> list[dict]:
    """8-K Item 1.05 (Material Cybersecurity Incidents) packets for one
    ticker, reusing sec_edgar submissions parsing. Hand-rolled; no
    edgartools dependency."""
    recent = payload.get("filings", {}).get("recent", {})
    n = len(recent.get("form", []))
    items_by_url = {}
    base = parse_submissions(payload, radar=RADAR, ticker=ticker,
                             forms=("8-K",), fetched_at_utc=fetched_at_utc)
    # Map source_url -> items string in filing order.
    from src.feeds.sec_edgar import filing_url
    urls = []
    for i in range(n):
        if recent["form"][i] == "8-K":
            urls.append(filing_url(payload.get("cik"),
                                   recent["accessionNumber"][i],
                                   recent["primaryDocument"][i]))
            items_by_url[urls[-1]] = recent.get("items", [""] * n)[i]
    packets = []
    for packet in base:
        if not is_item_105(items_by_url.get(packet["source_url"], "")):
            continue
        packets.append(build_packet(
            radar=RADAR, source_type="sec_8k_item105_p0_candidate",
            entity_ticker=ticker, event_date=packet["event_date"],
            source_url=packet["source_url"],
            verbatim_excerpt=packet["verbatim_excerpt"],
            severity_hint="high", fetched_at_utc=fetched_at_utc))
    return packets


def fetch_item_105(client, entities, prior_urls=None, fetched_at_utc=None):
    """Baseline (prior_urls None): record Item 1.05 filing URLs, emit none.
    Later: emit only URLs not in prior state."""
    ciks = fetch_ticker_ciks(client)
    packets, current_urls, errors, checked = [], [], [], []
    for ticker, cfg in entities.items():
        # cfg cik override: delisted tickers (CYBR) drop out of SEC
        # company_tickers but submissions by CIK still work.
        cik = (cfg or {}).get("cik") or ciks.get(ticker)
        if not cik:
            errors.append(f"{ticker}: no CIK in SEC company_tickers")
            continue
        try:
            payload = fetch_submissions(client, cik)
        except Exception as exc:  # per-ticker isolation, never silent
            errors.append(f"{ticker}: {exc}")
            continue
        checked.append(ticker)
        for packet in filter_item_105(payload, ticker, fetched_at_utc):
            current_urls.append(packet["source_url"])
            if prior_urls is not None and packet["source_url"] not in prior_urls:
                packets.append(packet)
    return {"packets": packets,
            "state": {"sec_item105_urls": sorted(set(current_urls))},
            "detail": {"tickers_checked": checked,
                       "item105_filings_in_recent": len(set(current_urls))},
            "errors": errors}


# --- MITRE ATT&CK STIX release ---------------------------------------------
def parse_stix_release(payload: dict, prior_tag=None,
                       fetched_at_utc: str | None = None):
    tag = payload.get("tag_name", "")
    packets = []
    if prior_tag is not None and tag and tag != prior_tag:
        packets.append(build_packet(
            radar=RADAR, source_type="mitre_attack_stix_release",
            entity_ticker="MITRE",
            event_date=str(payload.get("published_at", ""))[:10] or "1970-01-01",
            source_url=payload.get("html_url") or
            "https://github.com/mitre-attack/attack-stix-data/releases",
            verbatim_excerpt=(
                f"MITRE ATT&CK STIX release {tag} "
                f"({payload.get('name','')}), previous tracked tag {prior_tag}"),
            severity_hint="medium", fetched_at_utc=fetched_at_utc))
    return packets, tag


def fetch_stix_release(client, prior_tag=None, fetched_at_utc=None,
                       url=MITRE_RELEASE_URL):
    payload = _get_json(client, url, "MITRE ATT&CK releases")
    packets, tag = parse_stix_release(payload, prior_tag, fetched_at_utc)
    return {"packets": packets, "state": {"mitre_release_tag": tag},
            "detail": {"latest_tag": tag,
                       "published_at": payload.get("published_at")}}


# --- FedRAMP -----------------------------------------------------------------
def parse_fedramp(payload: dict, entities: dict, prior_products=None,
                  fetched_at_utc: str | None = None):
    """Provider authorization-status diff for tracked vendors.

    State: {product_id: {ticker, csp, cso, status}}. Baseline emits none;
    later runs emit new tracked products and status changes.
    """
    index = exact_match_index(entities, "fedramp_provider_names")
    meta_date = str(payload.get("meta", {}).get("last_change", ""))[:10]
    current, packets = {}, []
    for product in payload.get("data", {}).get("Products", []):
        ticker = index.get(normalize_name(product.get("csp", "")))
        if not ticker:
            continue
        pid = str(product.get("id", ""))
        record = {"ticker": ticker, "csp": product.get("csp", ""),
                  "cso": product.get("cso", ""),
                  "status": product.get("status", "")}
        current[pid] = record
        if prior_products is None:
            continue
        prior = prior_products.get(pid)
        if prior is not None and prior.get("status") == record["status"]:
            continue
        change = ("new tracked product" if prior is None else
                  f"status {prior.get('status','')} -> {record['status']}")
        packets.append(build_packet(
            radar=RADAR, source_type="fedramp_authorization_change",
            entity_ticker=ticker,
            event_date=(str(product.get("auth_date") or "")[:10]
                        or meta_date or "1970-01-01"),
            source_url=FEDRAMP_DATA_URL,
            verbatim_excerpt=(
                f"FedRAMP {change}: {record['csp']} — {record['cso']} "
                f"({pid}), status {record['status']}"),
            severity_hint="medium", fetched_at_utc=fetched_at_utc))
    return packets, current


def fetch_fedramp(client, entities, prior_products=None,
                  fetched_at_utc=None, url=FEDRAMP_DATA_URL):
    payload = _get_json(client, url, "FedRAMP marketplace data")
    packets, current = parse_fedramp(payload, entities, prior_products,
                                     fetched_at_utc)
    by_ticker = {}
    for record in current.values():
        by_ticker[record["ticker"]] = by_ticker.get(record["ticker"], 0) + 1
    return {"packets": packets, "state": {"fedramp_products": current},
            "detail": {"data_last_change": payload.get("meta", {}).get("last_change"),
                       "tracked_products": len(current),
                       "tracked_products_by_ticker": by_ticker,
                       "tickers_with_no_products":
                           [t for t in entities if t not in by_ticker]}}
