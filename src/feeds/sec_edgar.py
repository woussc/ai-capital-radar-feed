"""Shared SEC EDGAR watcher across all 4 radars.

Reads data.sec.gov/submissions/CIK{cik}.json, filters 8-K/10-Q/10-K/6-K/20-F,
emits ALCE packets with canonical SEC URLs. Parsing is pure and fixture-
testable offline; network goes through core.http_client.
"""
from __future__ import annotations

import json

from src.core.alce_packet import build_packet

WATCHED_FORMS = ("8-K", "10-Q", "10-K", "6-K", "20-F")
SUBMISSIONS_URL = "https://data.sec.gov/submissions/CIK{cik}.json"
COMPANY_TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"


def cik10(cik: int | str) -> str:
    return str(int(cik)).zfill(10)


def parse_company_tickers(payload: dict) -> dict[str, str]:
    """SEC company_tickers.json -> {TICKER: cik10}. First listing wins."""
    out: dict[str, str] = {}
    for entry in payload.values():
        ticker = str(entry.get("ticker", "")).upper()
        if ticker and ticker not in out:
            out[ticker] = cik10(entry["cik_str"])
    return out


def filing_url(cik: int | str, accession: str, primary_document: str) -> str:
    acc_nodash = accession.replace("-", "")
    return (f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/"
            f"{acc_nodash}/{primary_document}")


def parse_submissions(payload: dict, *, radar: str, ticker: str,
                      forms=WATCHED_FORMS, fetched_at_utc: str | None = None,
                      limit: int | None = None) -> list[dict]:
    """EDGAR submissions JSON -> ALCE packets for watched forms, newest first
    (EDGAR returns recent filings newest-first)."""
    cik = payload.get("cik")
    recent = payload.get("filings", {}).get("recent", {})
    packets = []
    n = len(recent.get("form", []))
    for i in range(n):
        form = recent["form"][i]
        if form not in forms:
            continue
        accession = recent["accessionNumber"][i]
        primary_doc = recent["primaryDocument"][i]
        items = recent.get("items", [""] * n)[i]
        description = recent.get("primaryDocDescription", [""] * n)[i]
        excerpt_parts = [f"Form {form} filed {recent['filingDate'][i]}"]
        if items:
            excerpt_parts.append(f"Items: {items}")
        if description:
            excerpt_parts.append(description)
        packets.append(build_packet(
            radar=radar,
            source_type="sec_edgar",
            entity_ticker=ticker,
            event_date=recent["filingDate"][i],
            source_url=filing_url(cik, accession, primary_doc),
            verbatim_excerpt="; ".join(excerpt_parts),
            severity_hint="high" if form == "8-K" else "medium",
            fetched_at_utc=fetched_at_utc,
        ))
        if limit is not None and len(packets) >= limit:
            break
    return packets


def fetch_submissions(client, cik: int | str) -> dict:
    resp = client.get(SUBMISSIONS_URL.format(cik=cik10(cik)))
    if resp.status != 200:
        raise RuntimeError(f"EDGAR submissions CIK{cik10(cik)}: HTTP {resp.status}")
    return json.loads(resp.body.decode("utf-8"))


def fetch_ticker_ciks(client) -> dict[str, str]:
    resp = client.get(COMPANY_TICKERS_URL)
    if resp.status != 200:
        raise RuntimeError(f"EDGAR company_tickers: HTTP {resp.status}")
    return parse_company_tickers(json.loads(resp.body.decode("utf-8")))
