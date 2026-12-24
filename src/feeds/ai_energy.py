"""AI Energy & Grid deterministic feeds (Phase 3).

FERC eLibrary docket watch (Issuance = P0), EIA-860M release index,
NRC advanced-reactor vendor pages, PJM cycle + ERCOT GIS interconnection
queues with the hard LBNL 13% completion haircut.

Haircut provenance: Lawrence Berkeley National Laboratory, Queued Up —
13% of generation capacity that requested interconnection during
2000-2020 had reached commercial operation by end-2025 (19% by project
count; most of the rest withdrew). It is a historical cohort completion
rate, applied here as a deliberate conservative convention to every
active/unexecuted queue MW record: haircut_mw = round(raw_mw * 0.13, 2).
Withdrawn and already-operational (synchronization-approved / in-service)
records are excluded from aggregates. Firm = interconnection agreement
executed (ERCOT IA Signed date; PJM Final Agreement stage), soft = pre-IA.
The haircut is applied to firm, soft and total through apply_haircut(),
the single choke point guarded in tests/test_schema_guards.py.

Baseline semantics: first run establishes state and emits no deltas,
except FERC Issuance records filed in the last 30 days (backfill, the
CISA KEV precedent). Queue aggregates are reported in health detail and
state on every run; aggregate ALCE packets emit from run 2 when the
aggregate changes. Parsers are pure/fixture-testable; network goes
through core.http_client. No LLM calls, no email code.
"""
from __future__ import annotations

import hashlib
import io
import json
import re
import time
import xml.etree.ElementTree as ET
from datetime import date, timedelta

from src.core.alce_packet import build_packet

RADAR = "ai_energy_grid"
HAIRCUT = 0.13
FERC_SEARCH_URL = ("https://elibrary.ferc.gov/eLibraryWebAPI/api/Search/"
                   "AdvancedSearch")
FERC_WEB_URL = "https://elibrary.ferc.gov/eLibrary/search"
EIA_860M_INDEX_URL = "https://www.eia.gov/electricity/data/eia860m/"
PJM_QUEUE_URL = ("https://www.pjm.com/m/ProjectTransition/"
                 "GenerateXMLTransitionProjectsAll")
ERCOT_MIS_URL = ("https://www.ercot.com/misapp/servlets/"
                 "IceDocListJsonWS?reportTypeId=15933")
ERCOT_DOWNLOAD_URL = ("https://www.ercot.com/misdownload/servlets/"
                      "mirDownload?doclookupId={doc_id}")
# Successor dockets carrying RM26-4 / EL25-49 follow-on action. Noted for
# Gemini, deliberately NOT tracked in Phase 3 (approved default).
FERC_SUCCESSOR_DOCKETS = ("EL26-67..EL26-72", "ER27-5xx tariff filings",
                          "ER27-520", "ER27-531")


def apply_haircut(raw_mw: float) -> float:
    """The single LBNL haircut choke point. Every queue MW aggregate and
    record passes through here; the CI guard pins the exact factor."""
    return round(float(raw_mw) * HAIRCUT, 2)


def queue_record(record_id: str, status: str, fuel: str, raw_mw: float,
                 firm: bool) -> dict:
    """One normalized unexecuted queue record. haircut_mw is always
    present — dropping it is a schema-guard failure."""
    raw = round(float(raw_mw), 2)
    return {"id": str(record_id), "status": status, "fuel": fuel or "unknown",
            "raw_mw": raw, "firm": bool(firm),
            "haircut_mw": apply_haircut(raw)}


def aggregate_queue(records: list[dict]) -> dict:
    """Raw/firm/soft/haircut aggregates + by-fuel/status raw MW."""
    firm_raw = round(sum(r["raw_mw"] for r in records if r["firm"]), 2)
    soft_raw = round(sum(r["raw_mw"] for r in records if not r["firm"]), 2)
    raw_total = round(firm_raw + soft_raw, 2)
    by_fuel: dict[str, float] = {}
    by_status: dict[str, float] = {}
    for r in records:
        by_fuel[r["fuel"]] = round(by_fuel.get(r["fuel"], 0.0)
                                   + r["raw_mw"], 2)
        by_status[r["status"]] = round(by_status.get(r["status"], 0.0)
                                       + r["raw_mw"], 2)
    return {
        "project_count": len(records),
        "raw_mw": raw_total,
        "firm_backlog_mw": firm_raw,
        "soft_slot_mw": soft_raw,
        "haircut_mw": apply_haircut(raw_total),
        "firm_haircut_mw": apply_haircut(firm_raw),
        "soft_haircut_mw": apply_haircut(soft_raw),
        "raw_mw_by_fuel": dict(sorted(by_fuel.items())),
        "raw_mw_by_status": dict(sorted(by_status.items())),
    }


def _queue_packet(iso: str, aggregate: dict, prior_aggregate,
                  source_url: str, event_date: str,
                  fetched_at_utc: str | None) -> dict:
    delta = ""
    if prior_aggregate:
        delta = (f" Delta vs prior run: raw "
                 f"{aggregate['raw_mw'] - prior_aggregate.get('raw_mw', 0):+,.2f} MW, "
                 f"haircut {aggregate['haircut_mw'] - prior_aggregate.get('haircut_mw', 0):+,.2f} MW, "
                 f"projects {aggregate['project_count'] - prior_aggregate.get('project_count', 0):+d}.")
    return build_packet(
        radar=RADAR, source_type=f"{iso.lower()}_queue_aggregate",
        entity_ticker=f"{iso}_QUEUE", event_date=event_date,
        source_url=source_url,
        verbatim_excerpt=(
            f"{iso} interconnection queue (active/unexecuted): "
            f"{aggregate['project_count']} projects, raw_mw="
            f"{aggregate['raw_mw']:,.2f}, firm_backlog_mw="
            f"{aggregate['firm_backlog_mw']:,.2f}, soft_slot_mw="
            f"{aggregate['soft_slot_mw']:,.2f}, haircut_mw="
            f"{aggregate['haircut_mw']:,.2f} (LBNL 0.13), "
            f"firm_haircut_mw={aggregate['firm_haircut_mw']:,.2f}, "
            f"soft_haircut_mw={aggregate['soft_haircut_mw']:,.2f}." + delta),
        severity_hint="medium", fetched_at_utc=fetched_at_utc)


def _queue_result(iso, records, excluded, prior_state, source_url,
                  event_date, fetched_at_utc, extra_detail=None):
    aggregate = aggregate_queue(records)
    prior_aggregate = (prior_state or {}).get("aggregate")
    packets = []
    if prior_state is not None and prior_aggregate != aggregate:
        packets.append(_queue_packet(iso, aggregate, prior_aggregate,
                                     source_url, event_date,
                                     fetched_at_utc))
    # Compact per-project state: id -> [status, raw_mw, firm, haircut_mw].
    projects = {r["id"]: [r["status"], r["raw_mw"], int(r["firm"]),
                          r["haircut_mw"]] for r in records}
    detail = {"aggregate": aggregate, "excluded_records": excluded,
              "baseline": prior_state is None}
    detail.update(extra_detail or {})
    return {"packets": packets,
            "state": {f"{iso.lower()}_queue": {
                "aggregate": aggregate, "projects": projects,
                "as_of": event_date}},
            "detail": detail}


# --- PJM cycle queue ---------------------------------------------------------
_PJM_TERMINAL = {"withdrawn", "terminated", "cancelled", "canceled"}
_PJM_FIRM_STAGES = {"final agreement"}


def _mw(*values) -> float:
    for value in values:
        try:
            number = float(str(value).strip())
        except (TypeError, ValueError):
            continue
        if number > 0:
            return number
    return 0.0


def parse_pjm_xml(body: bytes):
    """PJM cycle export XML -> (unexecuted records, excluded count).

    MW basis: MWEnergy, else MWCapacity, else MWO (documented choice;
    MWO can exceed energy MW for hybrid/storage). Firm = Final Agreement
    stage (GIA executed). Withdrawn/terminated excluded; records with an
    ActualInServiceDate are operational and excluded.
    """
    root = ET.fromstring(body)
    records, excluded = [], 0
    for project in root.findall("Project"):
        status = (project.findtext("Status") or "").strip()
        stage = (project.findtext("Stage") or "").strip()
        in_service = (project.findtext("ActualInServiceDate") or "").strip()
        mw = _mw(project.findtext("MWEnergy"),
                 project.findtext("MWCapacity"), project.findtext("MWO"))
        if status.lower() in _PJM_TERMINAL or in_service or mw <= 0:
            excluded += 1
            continue
        records.append(queue_record(
            project.findtext("ProjectNumber") or "",
            f"{status}/{stage}" if stage else status,
            (project.findtext("Fuel") or "").strip() or "unknown",
            mw, firm=stage.lower() in _PJM_FIRM_STAGES))
    return records, excluded


def fetch_pjm_queue(client, prior_state=None, today=None,
                    fetched_at_utc=None, url=PJM_QUEUE_URL):
    resp = client.post(url, data=b"")
    if resp.status != 200 or b"<Projects" not in resp.body[:200]:
        raise RuntimeError(
            f"PJM cycle queue export: HTTP {resp.status}, "
            f"{len(resp.body)} bytes, not queue XML "
            f"(gridstatus fallback noted for Gemini, not adopted)")
    records, excluded = parse_pjm_xml(resp.body)
    event_date = (today or date.today()).isoformat()
    return _queue_result(
        "PJM", records, excluded, prior_state, url, event_date,
        fetched_at_utc,
        {"scope": "cycle projects only (TC1/TC2/C01 export); serial "
                  "PlanningQueues.xml not included",
         "mw_basis": "MWEnergy else MWCapacity else MWO"})


# --- ERCOT GIS queue -----------------------------------------------------------
def parse_ercot_xlsx(body: bytes):
    """ERCOT GIS workbook -> (unexecuted records, excluded count).

    Reads Project Details - Large Gen + Small Gen. Header row is found by
    the INR cell, not a fixed offset. Firm = IA Signed date present.
    Excluded: Approved for Synchronization date present (operational),
    capacity <= 0 (repowering net-change rows), missing INR.
    """
    import openpyxl  # pinned dependency, xlsx only

    workbook = openpyxl.load_workbook(io.BytesIO(body), read_only=True,
                                      data_only=True)
    records, excluded = [], 0
    for sheet in ("Project Details - Large Gen",
                  "Project Details - Small Gen"):
        if sheet not in workbook.sheetnames:
            continue
        rows = workbook[sheet].iter_rows(values_only=True)
        header = None
        for row in rows:
            if header is None:
                if row and str(row[0]).strip() == "INR":
                    header = {str(c).strip(): i for i, c in enumerate(row)
                              if c is not None}
                continue
            inr = row[header["INR"]]
            if not inr:
                continue
            capacity = row[header.get("Capacity (MW)", -1)]
            ia_signed = row[header.get("IA Signed", -1)]
            sync = row[header.get("Approved for Synchronization", -1)]
            try:
                mw = float(capacity)
            except (TypeError, ValueError):
                mw = 0.0
            if sync is not None or mw <= 0:
                excluded += 1
                continue
            phase = ""
            if "GIM Study Phase" in header:
                phase = str(row[header["GIM Study Phase"]] or "")
            records.append(queue_record(
                str(inr), phase or "small_gen",
                str(row[header.get("Fuel", -1)] or "unknown"), mw,
                firm=ia_signed is not None))
    return records, excluded


def fetch_ercot_queue(client, prior_state=None, today=None,
                      fetched_at_utc=None, mis_url=ERCOT_MIS_URL):
    resp = client.get(mis_url)
    if resp.status != 200:
        raise RuntimeError(f"ERCOT MIS doc list: HTTP {resp.status}")
    payload = json.loads(resp.body.decode("utf-8"))
    docs = [d["Document"] for d in
            payload["ListDocsByRptTypeRes"]["DocumentList"]]
    gis = [d for d in docs
           if str(d.get("FriendlyName", "")).startswith("GIS_Report")]
    if not gis:
        raise RuntimeError("ERCOT MIS: no GIS_Report document listed")
    latest = max(gis, key=lambda d: str(d.get("PublishDate", "")))
    doc_id = latest["DocID"]
    download = client.get(ERCOT_DOWNLOAD_URL.format(doc_id=doc_id))
    if download.status != 200 or download.body[:2] != b"PK":
        raise RuntimeError(
            f"ERCOT GIS download doc {doc_id}: HTTP {download.status}, "
            f"{len(download.body)} bytes, not xlsx")
    records, excluded = parse_ercot_xlsx(download.body)
    event_date = str(latest.get("PublishDate", ""))[:10] or \
        (today or date.today()).isoformat()
    return _queue_result(
        "ERCOT", records, excluded, prior_state,
        ERCOT_DOWNLOAD_URL.format(doc_id=doc_id), event_date,
        fetched_at_utc,
        {"report": latest.get("FriendlyName"), "doc_id": str(doc_id),
         "mw_basis": "Capacity (MW) as reported; repowering net-change "
                     "rows <= 0 excluded"})


# --- FERC eLibrary -------------------------------------------------------------
def ferc_search_body(docket: str, page: int, per_page: int = 100) -> dict:
    """AdvancedSearch body shape reconstructed from the eLibrary SPA /
    third-party wrappers and verified live 2026-12-24. docketSearches
    with empty subDocketNumbers matches the whole docket family."""
    return {"searchText": "*", "searchFullText": True,
            "searchDescription": True, "dateSearches": [],
            "availability": None, "affiliations": [], "categories": [],
            "libraries": [], "accessionNumber": None, "eFiling": False,
            "docketSearches": [{"docketNumber": docket,
                                "subDocketNumbers": []}],
            "resultsPerPage": per_page, "curPage": page,
            "classTypes": [], "sortBy": "", "groupBy": "NONE",
            "idolResultID": "", "allDates": False}


def _ferc_date(value: str) -> str:
    match = re.match(r"(\d{2})/(\d{2})/(\d{4})", str(value or ""))
    if not match:
        return ""
    return f"{match.group(3)}-{match.group(1)}-{match.group(2)}"


def parse_ferc_hits(hits: list[dict], dockets, prior_accessions=None,
                    today: date | None = None, backfill_days: int = 30,
                    fetched_at_utc: str | None = None):
    """Hits -> (packets, current accession ids, matched count).

    Only hits whose docketNumbers include a tracked docket family are
    kept (cross-filed successor-docket hits without the tracked docket
    are dropped). Issuance = P0_CANDIDATE/high; Submittal = medium.
    Baseline: emit Issuance filed within backfill_days only.
    """
    today = today or date.today()
    cutoff = (today - timedelta(days=backfill_days)).isoformat()
    packets, current, matched = [], [], 0
    for hit in hits:
        accession = hit.get("acesssionNumber") or hit.get("accessionNumber")
        if not accession:
            continue
        hit_dockets = hit.get("docketNumbers") or []
        family = next((d for d in dockets
                       if any(h == d or h.startswith(d + "-")
                              for h in hit_dockets)), None)
        if family is None:
            continue
        matched += 1
        current.append(accession)
        category = str(hit.get("category") or "")
        filed = _ferc_date(hit.get("filedDate")) or \
            _ferc_date(hit.get("issuedDate"))
        if prior_accessions is None:
            emit = category == "Issuance" and filed >= cutoff
        else:
            emit = accession not in prior_accessions
        if not emit or not filed:
            continue
        classes = ", ".join(
            f"{c.get('documentClass','')}/{c.get('documentType','')}"
            for c in hit.get("classTypes") or [])
        packets.append(build_packet(
            radar=RADAR,
            source_type=("ferc_issuance_p0_candidate"
                         if category == "Issuance" else "ferc_submittal"),
            entity_ticker="FERC_" + family.replace("-", "_"),
            event_date=filed, source_url=FERC_WEB_URL,
            verbatim_excerpt=(
                f"FERC {category} {accession} in {family} family "
                f"({', '.join(hit_dockets)}), filed {filed}: "
                f"{hit.get('description','')} [{classes}]"),
            severity_hint="high" if category == "Issuance" else "medium",
            fetched_at_utc=fetched_at_utc))
    return packets, sorted(set(current)), matched


def fetch_ferc(client, dockets, prior_accessions=None, today=None,
               backfill_days=30, max_pages=10, fetched_at_utc=None,
               url=FERC_SEARCH_URL):
    hits, detail_dockets, errors = [], {}, []
    for docket in dockets:
        fetched_pages, total = 0, None
        for page in range(1, max_pages + 1):
            # FERC's backend intermittently aborts TLS / truncates bodies
            # (verified 2026-12-24); retry the page with backoff.
            payload, page_error = None, None
            for attempt in range(6):
                try:
                    resp = client.post(url, data=json.dumps(
                        ferc_search_body(docket, page)).encode(),
                        content_type="application/json")
                except Exception as exc:
                    page_error = str(exc)
                    time.sleep(2 * (attempt + 1))
                    continue
                if resp.status != 200:
                    page_error = f"HTTP {resp.status}"
                    time.sleep(2 * (attempt + 1))
                    continue
                try:
                    candidate = json.loads(resp.body.decode("utf-8"))
                except (ValueError, UnicodeDecodeError) as exc:
                    page_error = f"bad JSON {exc}"
                    time.sleep(2 * (attempt + 1))
                    continue
                if not candidate.get("success"):
                    page_error = str(candidate.get("errorMessage"))
                    time.sleep(2 * (attempt + 1))
                    continue
                payload = candidate
                break
            if payload is None:
                errors.append(f"{docket} page {page}: {page_error}")
                break
            total = payload.get("totalHits")
            page_hits = payload.get("searchHits") or []
            hits.extend(page_hits)
            fetched_pages = page
            if len(page_hits) < 100 or (total is not None
                                        and page * 100 >= total):
                break
        detail_dockets[docket] = {"total_hits": total,
                                  "pages_fetched": fetched_pages,
                                  "truncated": bool(total and
                                                    fetched_pages * 100
                                                    < total)}
    if not hits and errors:
        raise RuntimeError("FERC eLibrary: " + "; ".join(errors))
    packets, accessions, matched = parse_ferc_hits(
        hits, dockets, prior_accessions, today, backfill_days,
        fetched_at_utc)
    return {"packets": packets,
            "state": {"ferc_accessions": accessions},
            "detail": {"dockets": detail_dockets,
                       "matched_hits": matched,
                       "successor_dockets_not_tracked":
                           list(FERC_SUCCESSOR_DOCKETS)},
            "errors": errors}


# --- EIA-860M ------------------------------------------------------------------
def parse_eia_index(html: str) -> list[str]:
    """Monthly generator xlsx paths from the EIA-860M index page,
    newest first as listed."""
    links = re.findall(r'href="([^"]*generator\d{4}\.xlsx)"', html, re.I)
    seen, out = set(), []
    for link in links:
        if link not in seen:
            seen.add(link)
            out.append(link)
    return out


def fetch_eia_860m(client, prior_latest=None, today=None,
                   fetched_at_utc=None, index_url=EIA_860M_INDEX_URL):
    """Release detection from the public index. The xlsx download is
    attempted and parsed with openpyxl when it returns a real workbook;
    EIA's bot wall (HTML instead of xlsx, verified 2026-12-24) lands as
    an explicit DEGRADED error, never a silent drop. EIA_API_KEY is
    optional and not required for the index route."""
    resp = client.get(index_url)
    if resp.status != 200:
        raise RuntimeError(f"EIA-860M index: HTTP {resp.status}")
    releases = parse_eia_index(resp.body.decode("utf-8", "replace"))
    if not releases:
        raise RuntimeError("EIA-860M index: no generator xlsx links found")
    latest = releases[0]
    latest_url = latest if latest.startswith("http") else \
        "https://www.eia.gov" + latest
    errors, detail = [], {"latest_release": latest,
                          "releases_listed": len(releases)}
    download = client.get(latest_url)
    if download.status == 200 and download.body[:2] == b"PK":
        import openpyxl
        workbook = openpyxl.load_workbook(io.BytesIO(download.body),
                                          read_only=True, data_only=True)
        detail["xlsx_sheets"] = {name: workbook[name].max_row
                                 for name in workbook.sheetnames}
    else:
        errors.append(
            f"DEGRADED: EIA-860M xlsx download HTTP {download.status}, "
            f"{len(download.body)} bytes, not a workbook (bot wall); "
            f"index release detection only, no EIA_API_KEY provisioned")
    packets = []
    if prior_latest is not None and latest != prior_latest:
        packets.append(build_packet(
            radar=RADAR, source_type="eia_860m_release",
            entity_ticker="EIA_860M",
            event_date=(today or date.today()).isoformat(),
            source_url=index_url,
            verbatim_excerpt=(f"New EIA-860M monthly release listed: "
                              f"{latest} (previous {prior_latest})"),
            severity_hint="medium", fetched_at_utc=fetched_at_utc))
    return {"packets": packets, "state": {"eia_860m_latest": latest},
            "detail": detail, "errors": errors}


# --- NRC vendor pages ------------------------------------------------------------
def parse_nrc_page(html: str, vendor_name: str) -> dict:
    """Content hash + status lines (vendor mentions / last-reviewed)."""
    text = re.sub(r"<script.*?</script>|<style.*?</style>", " ", html,
                  flags=re.S | re.I)
    text = re.sub(r"<[^>]+>", "\n", text)
    lines = [re.sub(r"\s+", " ", line).strip() for line in text.splitlines()]
    lines = [line for line in lines if line]
    status_lines = [line for line in lines
                    if vendor_name.lower() in line.lower()
                    or "last reviewed" in line.lower()
                    or "last updated" in line.lower()][:12]
    digest = hashlib.sha256("\n".join(lines).encode()).hexdigest()
    return {"content_hash": digest, "status_lines": status_lines}


def fetch_nrc(client, entities, prior_pages=None, today=None,
              fetched_at_utc=None):
    """Vendor licensing pages from entity_map energy nrc_url entries.
    Baseline records hashes; later hash changes emit a packet."""
    packets, current, errors, checked = [], {}, [], []
    for ticker, cfg in entities.items():
        url = cfg.get("nrc_url")
        if not url:
            continue
        resp = client.get(url)
        if resp.status == 403:  # intermittent NRC bot wall; retry once
            resp = client.get(url)
        if resp.status != 200:
            errors.append(f"{ticker}: NRC page HTTP {resp.status} {url}")
            if prior_pages and ticker in prior_pages:
                current[ticker] = prior_pages[ticker]
            continue
        parsed = parse_nrc_page(resp.body.decode("utf-8", "replace"),
                                cfg.get("name", ticker))
        current[ticker] = parsed
        checked.append(ticker)
        prior = (prior_pages or {}).get(ticker)
        if prior_pages is not None and prior and \
                prior.get("content_hash") != parsed["content_hash"]:
            packets.append(build_packet(
                radar=RADAR, source_type="nrc_licensing_page_change",
                entity_ticker=ticker,
                event_date=(today or date.today()).isoformat(),
                source_url=url,
                verbatim_excerpt=(
                    f"NRC licensing page changed for {cfg.get('name')} "
                    f"({ticker}): " + " | ".join(parsed["status_lines"][:4])),
                severity_hint="medium", fetched_at_utc=fetched_at_utc))
    if not checked and errors:
        raise RuntimeError("NRC: " + "; ".join(errors))
    return {"packets": packets, "state": {"nrc_pages": current},
            "detail": {"vendors_checked": checked}, "errors": errors}
