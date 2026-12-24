"""AI BioPharma deterministic feeds (Phase 2).

ClinicalTrials.gov v2 status/phase/completion-date diff, openFDA
Drugs@FDA approvals + enforcement safety actions, bioRxiv/PubMed
literature capture tagged tier4 in source_type (never P0). Baseline
first run records state and emits no deltas. Parsers pure/fixture-
testable; network through core.http_client.
"""
from __future__ import annotations

import json
import re
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import date, timedelta

from src.core.alce_packet import build_packet
from src.core.names import contains_match, normalize_name

RADAR = "ai_biopharma"
CT_URL = "https://clinicaltrials.gov/api/v2/studies"
DRUGSFDA_URL = "https://api.fda.gov/drug/drugsfda.json"
ENFORCEMENT_URL = "https://api.fda.gov/drug/enforcement.json"
BIORXIV_DETAILS_URL = "https://api.biorxiv.org/details/biorxiv/{start}/{end}/{cursor}"
PUBMED_ESEARCH_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
PUBMED_ESUMMARY_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi"

PHASE_RANK = {"EARLY_PHASE1": 0, "PHASE1": 1, "PHASE2": 2, "PHASE3": 3,
              "PHASE4": 4, "NA": -1}


def _get(client, url: str):
    return client.get(url)


def _get_json(client, url: str, label: str) -> dict:
    resp = _get(client, url)
    if resp.status != 200:
        raise RuntimeError(f"{label}: HTTP {resp.status}")
    return json.loads(resp.body.decode("utf-8"))


def _parse_date(value: str):
    """YYYY-MM-DD or YYYY-MM -> date (first of month), else None."""
    match = re.match(r"^(\d{4})-(\d{2})(?:-(\d{2}))?", str(value or ""))
    if not match:
        return None
    return date(int(match.group(1)), int(match.group(2)),
                int(match.group(3) or 1))


# --- ClinicalTrials.gov v2 ---------------------------------------------------
def study_record(study: dict, ticker: str) -> dict:
    proto = study.get("protocolSection", {})
    ident = proto.get("identificationModule", {})
    status = proto.get("statusModule", {})
    design = proto.get("designModule", {})
    sponsor = (proto.get("sponsorCollaboratorsModule", {})
               .get("leadSponsor", {}).get("name", ""))
    return {
        "ticker": ticker,
        "nct_id": ident.get("nctId", ""),
        "title": ident.get("briefTitle", ""),
        "lead_sponsor": sponsor,
        "status": status.get("overallStatus", ""),
        "phases": design.get("phases", []),
        "primary_completion_date":
            status.get("primaryCompletionDateStruct", {}).get("date", ""),
        "last_update_post_date":
            status.get("lastUpdatePostDateStruct", {}).get("date", ""),
    }


def parse_studies(payload: dict, entities: dict) -> dict:
    """Studies payload -> {nct_id: record} for tracked lead sponsors only."""
    records = {}
    for study in payload.get("studies", []):
        sponsor = (study.get("protocolSection", {})
                   .get("sponsorCollaboratorsModule", {})
                   .get("leadSponsor", {}).get("name", ""))
        ticker = contains_match(entities, "clinicaltrials_sponsor_names", sponsor)
        if not ticker:
            continue
        record = study_record(study, ticker)
        if record["nct_id"]:
            records[record["nct_id"]] = record
    return records


def _phase_rank(phases) -> int:
    return max((PHASE_RANK.get(p, -1) for p in phases or []), default=-1)


def compact_study_state(current: dict) -> dict:
    """Prior-state form: {nct_id: [ticker, status, phases,
    primary_completion_date, last_update_post_date]}. Title/sponsor are
    re-read from the current record when a diff fires; storing them for
    >18k studies bloats state.json past push limits."""
    return {nct: [r["ticker"], r["status"], r["phases"],
                  r["primary_completion_date"], r["last_update_post_date"]]
            for nct, r in current.items()}


def _prior_record(entry) -> dict:
    if isinstance(entry, list):
        return {"ticker": entry[0], "status": entry[1], "phases": entry[2],
                "primary_completion_date": entry[3],
                "last_update_post_date": entry[4]}
    return entry


def diff_studies(prior: dict | None, current: dict,
                 fetched_at_utc: str | None = None) -> list[dict]:
    """Status change / phase advance / primary-completion slip >30 days /
    newly tracked NCT. Baseline (prior None) emits none."""
    if prior is None:
        return []
    packets = []
    for nct_id, record in sorted(current.items()):
        old = _prior_record(prior[nct_id]) if nct_id in prior else None
        changes = []
        severity = "medium"
        if old is None:
            changes.append(f"new tracked study, status {record['status']}")
        else:
            if old.get("status") != record["status"]:
                changes.append(f"status {old.get('status','')} -> {record['status']}")
                if record["status"] in ("SUSPENDED", "TERMINATED", "WITHDRAWN"):
                    severity = "high"
            if _phase_rank(record["phases"]) > _phase_rank(old.get("phases")):
                changes.append(
                    f"phase {','.join(old.get('phases') or [])} -> "
                    f"{','.join(record['phases'])}")
            old_pcd = _parse_date(old.get("primary_completion_date", ""))
            new_pcd = _parse_date(record["primary_completion_date"])
            if old_pcd and new_pcd and (new_pcd - old_pcd).days > 30:
                changes.append(
                    f"primary completion {old['primary_completion_date']} -> "
                    f"{record['primary_completion_date']} "
                    f"(slip {(new_pcd - old_pcd).days} days)")
        if not changes:
            continue
        packets.append(build_packet(
            radar=RADAR, source_type="clinicaltrials_status_change",
            entity_ticker=record["ticker"],
            event_date=record["last_update_post_date"] or "1970-01-01",
            source_url=f"https://clinicaltrials.gov/study/{nct_id}",
            verbatim_excerpt=(
                f"{nct_id} {record['title']} "
                f"(lead sponsor: {record['lead_sponsor']}): "
                + "; ".join(changes)),
            severity_hint=severity, fetched_at_utc=fetched_at_utc))
    return packets


def fetch_clinicaltrials(client, entities, prior=None, page_size=1000,
                         max_pages=3, fetched_at_utc=None, url=CT_URL):
    current, errors, truncated = {}, [], []
    for ticker, cfg in entities.items():
        for sponsor_name in cfg["clinicaltrials_sponsor_names"]:
            page_token, pages = None, 0
            while pages < max_pages:
                # Most-recently-updated first: if a sponsor query truncates
                # at max_pages, the dropped tail is the stalest studies.
                params = {"query.spons": sponsor_name,
                          "pageSize": page_size, "format": "json",
                          "sort": "LastUpdatePostDate:desc"}
                if page_token:
                    params["pageToken"] = page_token
                try:
                    payload = _get_json(
                        client, f"{url}?{urllib.parse.urlencode(params)}",
                        f"ClinicalTrials {sponsor_name}")
                except Exception as exc:
                    errors.append(f"{ticker}/{sponsor_name}: {exc}")
                    break
                for nct_id, record in parse_studies(payload, entities).items():
                    current.setdefault(nct_id, record)
                pages += 1
                page_token = payload.get("nextPageToken")
                if not page_token:
                    break
            else:
                if page_token:
                    truncated.append(f"{ticker}/{sponsor_name}")
    packets = diff_studies(prior, current, fetched_at_utc)
    by_ticker = {}
    for record in current.values():
        by_ticker[record["ticker"]] = by_ticker.get(record["ticker"], 0) + 1
    return {"packets": packets,
            "state": {"clinicaltrials": compact_study_state(current)},
            "detail": {"tracked_studies": len(current),
                       "studies_by_ticker": by_ticker,
                       "truncated_sponsor_queries": truncated},
            "errors": errors}


# --- openFDA -------------------------------------------------------------------
def parse_openfda(payload: dict, kind: str, ticker: str, prior_seen=None,
                  fetched_at_utc: str | None = None):
    """kind: 'drugsfda' approvals or 'enforcement' safety actions.
    Returns (packets, current_seen_ids). Baseline emits none."""
    packets, seen = [], []
    for result in payload.get("results", []):
        if kind == "drugsfda":
            app = result.get("application_number", "")
            sponsor = result.get("sponsor_name", "")
            products = ", ".join(
                p.get("brand_name", "") for p in result.get("products", [])
                if p.get("brand_name"))
            for submission in result.get("submissions", []):
                if submission.get("submission_status") != "AP":
                    continue
                sid = (f"{app}:{submission.get('submission_type','')}"
                       f"{submission.get('submission_number','')}:"
                       f"{submission.get('submission_status_date','')}")
                seen.append(sid)
                if prior_seen is None or sid in prior_seen:
                    continue
                raw_date = str(submission.get("submission_status_date", ""))
                event_date = (f"{raw_date[:4]}-{raw_date[4:6]}-{raw_date[6:8]}"
                              if len(raw_date) == 8 else "1970-01-01")
                packets.append(build_packet(
                    radar=RADAR, source_type="openfda_drugsfda_approval",
                    entity_ticker=ticker, event_date=event_date,
                    source_url="https://api.fda.gov/drug/drugsfda.json?search="
                               + urllib.parse.quote(
                                   f'application_number:"{app}"'),
                    verbatim_excerpt=(
                        f"Drugs@FDA approval {app} sponsor {sponsor} "
                        f"products {products} submission "
                        f"{submission.get('submission_type','')}"
                        f"{submission.get('submission_number','')} "
                        f"status AP {raw_date}"),
                    severity_hint="medium", fetched_at_utc=fetched_at_utc))
        else:  # enforcement
            recall = result.get("recall_number", "")
            if not recall:
                continue
            seen.append(recall)
            if prior_seen is None or recall in prior_seen:
                continue
            raw_date = str(result.get("report_date", ""))
            event_date = (f"{raw_date[:4]}-{raw_date[4:6]}-{raw_date[6:8]}"
                          if len(raw_date) == 8 else "1970-01-01")
            packets.append(build_packet(
                radar=RADAR, source_type="openfda_enforcement_safety",
                entity_ticker=ticker, event_date=event_date,
                source_url="https://api.fda.gov/drug/enforcement.json?search="
                           + urllib.parse.quote(f'recall_number:"{recall}"'),
                verbatim_excerpt=(
                    f"FDA enforcement {recall} {result.get('classification','')} "
                    f"firm {result.get('recalling_firm','')} "
                    f"product {result.get('product_description','')} "
                    f"reason {result.get('reason_for_recall','')}"),
                severity_hint="high" if result.get("classification") == "Class I"
                else "medium",
                fetched_at_utc=fetched_at_utc))
    return packets, seen


def fetch_openfda(client, entities, prior_seen=None, today=None,
                  lookback_days=365, limit=100, fetched_at_utc=None):
    today = today or date.today()
    start = (today - timedelta(days=lookback_days)).strftime("%Y%m%d")
    end = today.strftime("%Y%m%d")
    packets, seen, errors = [], [], []
    for ticker, cfg in entities.items():
        for term in cfg["openfda_search_terms"]:
            queries = [
                ("drugsfda", DRUGSFDA_URL,
                 f'sponsor_name:"{term}" AND '
                 f'submissions.submission_status_date:[{start} TO {end}]'),
                ("enforcement", ENFORCEMENT_URL,
                 f'recalling_firm:"{term}" AND '
                 f'report_date:[{start} TO {end}]'),
            ]
            for kind, base, search in queries:
                url = (f"{base}?" + urllib.parse.urlencode(
                    {"search": search, "limit": limit}))
                resp = _get(client, url)
                if resp.status == 404:
                    continue  # openFDA: no matches
                if resp.status != 200:
                    errors.append(f"{ticker}/{kind}: HTTP {resp.status}")
                    continue
                payload = json.loads(resp.body.decode("utf-8"))
                found, ids = parse_openfda(payload, kind, ticker, prior_seen,
                                           fetched_at_utc)
                packets.extend(found)
                seen.extend(ids)
    return {"packets": packets,
            "state": {"openfda_seen": sorted(set(seen))},
            "detail": {"tracked_records_in_lookback": len(set(seen)),
                       "lookback_days": lookback_days},
            "errors": errors}


# --- bioRxiv / PubMed (TIER4) --------------------------------------------------
def _literature_match(text: str, entities: dict, keywords) -> str | None:
    """Ticker if a sponsor name matches, else 'KEYWORD' sentinel handling
    is left to caller via keyword_hit. Returns ticker or None."""
    haystack = normalize_name(text)
    for ticker, cfg in entities.items():
        if normalize_name(cfg["name"]) in haystack:
            return ticker
    return None


def _keyword_hit(text: str, keywords) -> str | None:
    haystack = normalize_name(text)
    for keyword in keywords or []:
        if normalize_name(keyword) in haystack:
            return keyword
    return None


def parse_biorxiv_atom(xml_text: str, entities: dict, keywords=None,
                       prior_seen=None, fetched_at_utc=None):
    """Atom/RSS form (connect.biorxiv.org). Returns (packets, seen_dois)."""
    root = ET.fromstring(xml_text)
    ns = {"atom": "http://www.w3.org/2005/Atom"}
    packets, seen = [], []
    entries = root.findall("atom:entry", ns) or root.findall(".//item")
    for entry in entries:
        def text_of(tag):
            node = entry.find(f"atom:{tag}", ns)
            if node is None:
                node = entry.find(tag)
            return (node.text or "").strip() if node is not None else ""
        title, summary = text_of("title"), text_of("summary") or text_of("description")
        link_node = entry.find("atom:link", ns)
        link = (link_node.get("href") if link_node is not None else "") or text_of("link")
        doi = link.rstrip("/").split("/")[-1]
        ticker = _literature_match(f"{title} {summary}", entities, keywords)
        keyword = _keyword_hit(f"{title} {summary}", keywords)
        if not ticker and not keyword:
            continue
        seen.append(doi)
        if prior_seen is None or doi in prior_seen:
            continue
        packets.append(build_packet(
            radar=RADAR, source_type="biorxiv_tier4_preprint",
            entity_ticker=ticker or "AI_BIOPHARMA",
            event_date=(text_of("published") or text_of("pubDate"))[:10]
                       or "1970-01-01",
            source_url=link or "https://www.biorxiv.org",
            verbatim_excerpt=f"bioRxiv preprint: {title}",
            severity_hint="low", fetched_at_utc=fetched_at_utc))
    return packets, seen


def parse_biorxiv_json(payload: dict, entities: dict, keywords=None,
                       prior_seen=None, fetched_at_utc=None):
    packets, seen = [], []
    for paper in payload.get("collection", []):
        text = f"{paper.get('title','')} {paper.get('abstract','')} {paper.get('authors','')}"
        ticker = _literature_match(text, entities, keywords)
        keyword = _keyword_hit(text, keywords)
        if not ticker and not keyword:
            continue
        doi = paper.get("doi", "")
        seen.append(doi)
        if prior_seen is None or doi in prior_seen:
            continue
        packets.append(build_packet(
            radar=RADAR, source_type="biorxiv_tier4_preprint",
            entity_ticker=ticker or "AI_BIOPHARMA",
            event_date=str(paper.get("date", ""))[:10] or "1970-01-01",
            source_url=f"https://www.biorxiv.org/content/{doi}",
            verbatim_excerpt=f"bioRxiv preprint: {paper.get('title','')}",
            severity_hint="low", fetched_at_utc=fetched_at_utc))
    return packets, seen


def fetch_biorxiv(client, entities, keywords=None, prior_seen=None,
                  today=None, lookback_days=7, categories=("bioinformatics",),
                  max_pages=10, fetched_at_utc=None):
    today = today or date.today()
    start = (today - timedelta(days=lookback_days)).isoformat()
    packets, seen, errors, scanned = [], [], [], 0
    for category in categories:
        cursor = 0
        for _ in range(max_pages):
            url = (BIORXIV_DETAILS_URL.format(start=start,
                                              end=today.isoformat(),
                                              cursor=cursor)
                   + "?" + urllib.parse.urlencode({"category": category}))
            try:
                payload = _get_json(client, url, f"bioRxiv {category}")
            except Exception as exc:
                errors.append(f"{category}: {exc}")
                break
            scanned += len(payload.get("collection", []))
            found, ids = parse_biorxiv_json(payload, entities, keywords,
                                            prior_seen, fetched_at_utc)
            packets.extend(found)
            seen.extend(ids)
            total = int(payload.get("messages", [{}])[0].get("total", 0) or 0)
            cursor += len(payload.get("collection", []))
            if cursor >= total or not payload.get("collection"):
                break
    return {"packets": packets, "state": {"biorxiv_seen": sorted(set(seen))},
            "detail": {"papers_scanned": scanned,
                       "matched_in_lookback": len(set(seen)),
                       "categories": list(categories)},
            "errors": errors}


def parse_pubmed(esearch: dict, esummary: dict, entities: dict,
                 prior_seen=None, fetched_at_utc=None):
    packets, seen = [], []
    result = esummary.get("result", {})
    for pmid in esearch.get("esearchresult", {}).get("idlist", []):
        seen.append(str(pmid))
        if prior_seen is None or str(pmid) in prior_seen:
            continue
        record = result.get(str(pmid), {})
        title = record.get("title", "")
        ticker = _literature_match(title, entities, None)
        raw_date = str(record.get("pubdate", ""))
        match = re.match(r"(\d{4}) ([A-Z][a-z]{2}) (\d{1,2})", raw_date)
        if match:
            months = {m: i + 1 for i, m in enumerate(
                ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
                 "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"])}
            event_date = (f"{match.group(1)}-{months[match.group(2)]:02d}-"
                          f"{int(match.group(3)):02d}")
        else:
            event_date = f"{raw_date[:4]}-01-01" if raw_date[:4].isdigit() \
                else "1970-01-01"
        packets.append(build_packet(
            radar=RADAR, source_type="pubmed_tier4_literature",
            entity_ticker=ticker or "AI_BIOPHARMA",
            event_date=event_date,
            source_url=f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/",
            verbatim_excerpt=f"PubMed {pmid}: {title}",
            severity_hint="low", fetched_at_utc=fetched_at_utc))
    return packets, seen


def fetch_pubmed(client, entities, keywords=None, prior_seen=None,
                 today=None, lookback_days=30, retmax=100,
                 fetched_at_utc=None):
    today = today or date.today()
    sponsor_terms = " OR ".join(
        f'"{cfg["name"]}"[Affiliation]' for cfg in entities.values())
    keyword_terms = " OR ".join(f'"{k}"[Title/Abstract]'
                                 for k in (keywords or []))
    term = f"({sponsor_terms})" + (f" OR ({keyword_terms})" if keyword_terms else "")
    params = {"db": "pubmed", "term": term, "retmode": "json",
              "retmax": retmax, "sort": "pub_date",
              "mindate": (today - timedelta(days=lookback_days)).isoformat(),
              "maxdate": today.isoformat(), "datetype": "pdat"}
    esearch = _get_json(client, f"{PUBMED_ESEARCH_URL}?"
                        + urllib.parse.urlencode(params), "PubMed esearch")
    ids = esearch.get("esearchresult", {}).get("idlist", [])
    esummary = {"result": {}}
    if ids:
        esummary = _get_json(
            client, f"{PUBMED_ESUMMARY_URL}?" + urllib.parse.urlencode(
                {"db": "pubmed", "id": ",".join(ids), "retmode": "json"}),
            "PubMed esummary")
    packets, seen = parse_pubmed(esearch, esummary, entities, prior_seen,
                                 fetched_at_utc)
    return {"packets": packets, "state": {"pubmed_seen": sorted(set(seen))},
            "detail": {"matched_in_lookback": len(set(seen)),
                       "query_count": esearch.get("esearchresult", {})
                       .get("count")}}
