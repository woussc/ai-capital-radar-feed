"""AI Infrastructure deterministic feeds (Phase 3).

TSMC monthly revenue via SEC 6-K (P0 on new release; investor.tsmc.com
is bot-walled, attempted and health-logged), Taiwan MOF HS-section
exports (section 16 machinery & electrical contains HS 8471/8542; the
HS 4-digit chapter endpoint is not verified, so section data is never
labelled as HS4), hundredthrun/gpu-cloud-prices medians, and EDGAR
XBRL companyconcept deltas + submissions packets for infra tickers.

Baseline semantics: first run establishes state and emits no deltas,
except the latest TSMC monthly revenue release (P0 backfill). SPV /
D&A useful-life filing-text scanning is a noted gap, not implemented.
Parsers are pure/fixture-testable; network via core.http_client.
"""
from __future__ import annotations

import csv
import html as html_lib
import io
import json
import re
import statistics
from datetime import date

from src.core.alce_packet import build_packet
from src.feeds.sec_edgar import (fetch_submissions, fetch_ticker_ciks,
                                 filing_url, parse_submissions)

RADAR = "ai_infrastructure"
TSMC_CIK = 1046179
TSMC_INVESTOR_URL = "https://investor.tsmc.com/english/monthly-revenue/{year}"
MOF_HS_SECTION_URL = (
    "https://web02.mof.gov.tw/njswww/webMain.aspx?sys=220&ym=9000&kind=21"
    "&type=4&funid=i9901&cycle=41&outmode=12&compmode=00&outkind=1"
    "&fldspc=0,1,3,4,&codlst0=11&codspc1=0,20,&utf=1")
GPU_PRICES_URL = ("https://raw.githubusercontent.com/hundredthrun/"
                  "gpu-cloud-prices/main/data/gpu_prices.csv")
CONCEPT_URL = ("https://data.sec.gov/api/xbrl/companyconcept/"
               "CIK{cik}/us-gaap/{concept}.json")
# Concept availability varies by filer (IFRS filers TSM/ASML may 404 on
# us-gaap concepts); a missing concept is a health detail, not a failure.
EDGAR_CONCEPTS = ("PaymentsToAcquirePropertyPlantAndEquipment",
                  "OperatingLeaseLiability",
                  "RevenueRemainingPerformanceObligation")
GPU_MODELS = ("H100", "H200", "B200", "GB200")
_MONTHS = {name: i + 1 for i, name in enumerate(
    ["January", "February", "March", "April", "May", "June", "July",
     "August", "September", "October", "November", "December"])}


# --- TSMC monthly revenue ------------------------------------------------------
def parse_tsmc_revenue_doc(document: str) -> dict | None:
    """6-K revenue release HTML/text -> period + NT$ figures + MoM/YoY."""
    text = re.sub(r"<[^>]+>", " ", document)
    text = html_lib.unescape(re.sub(r"\s+", " ", text))
    match = re.search(
        r"revenue for (\w+) (\d{4}) was approximately NT\$([\d,]+\.?\d*) "
        r"billion, an? (increase|decrease) of ([\d.]+) percent from "
        r"(\w+) (\d{4}) and an? (increase|decrease) of ([\d.]+) percent "
        r"from (\w+) (\d{4})", text)
    if not match:
        return None
    (month, year, revenue, mom_dir, mom, _pm, _py,
     yoy_dir, yoy, _ym, _yy) = match.groups()
    if month not in _MONTHS:
        return None
    return {"period": f"{year}-{_MONTHS[month]:02d}",
            "revenue_nt_billion": float(revenue.replace(",", "")),
            "mom_pct": float(mom) * (1 if mom_dir == "increase" else -1),
            "yoy_pct": float(yoy) * (1 if yoy_dir == "increase" else -1)}


def fetch_tsmc_revenue(client, prior_accession=None, today=None,
                       fetched_at_utc=None):
    """Latest TSMC revenue 6-K from EDGAR submissions. Baseline emits the
    latest month as P0 backfill; later runs emit only a new accession.
    The investor page is attempted and its status health-logged."""
    today = today or date.today()
    payload = fetch_submissions(client, TSMC_CIK)
    recent = payload.get("filings", {}).get("recent", {})
    found = None
    for i, form in enumerate(recent.get("form", [])):
        document = recent["primaryDocument"][i]
        if form == "6-K" and "revenue" in document.lower():
            found = (recent["accessionNumber"][i], document,
                     recent["filingDate"][i])
            break
    if not found:
        raise RuntimeError("TSMC: no revenue 6-K in recent submissions")
    accession, document, filing_date = found
    url = filing_url(TSMC_CIK, accession, document)
    resp = client.get(url)
    if resp.status != 200:
        raise RuntimeError(f"TSMC revenue 6-K {accession}: HTTP {resp.status}")
    parsed = parse_tsmc_revenue_doc(resp.body.decode("utf-8", "replace"))
    if not parsed:
        raise RuntimeError(f"TSMC revenue 6-K {accession}: "
                           f"revenue figures not parseable")
    investor = client.get(TSMC_INVESTOR_URL.format(year=today.year))
    packets = []
    if prior_accession is None or accession != prior_accession:
        packets.append(build_packet(
            radar=RADAR, source_type="tsmc_monthly_revenue_p0_candidate",
            entity_ticker="TSM", event_date=filing_date, source_url=url,
            verbatim_excerpt=(
                f"TSMC {parsed['period']} revenue NT$"
                f"{parsed['revenue_nt_billion']:,.2f} billion, "
                f"MoM {parsed['mom_pct']:+.1f}%, YoY {parsed['yoy_pct']:+.1f}% "
                f"(SEC 6-K {accession} filed {filing_date})"),
            severity_hint="high", fetched_at_utc=fetched_at_utc))
    return {"packets": packets,
            "state": {"tsmc_revenue": {"accession": accession, **parsed}},
            "detail": {"accession": accession, **parsed,
                       "investor_page_http_status": investor.status,
                       "investor_page_note": "bot wall expected; SEC 6-K "
                                             "is the primary route"}}


# --- Taiwan MOF HS-section exports ----------------------------------------------
def _mof_number(value: str) -> float | None:
    cleaned = str(value or "").strip().replace(",", "")
    if cleaned in ("", "－", "-"):
        return None
    try:
        return float(cleaned)
    except ValueError:
        return None


def parse_mof_hs_section(csv_text: str) -> dict:
    """MOF HS-section x major-partner export CSV -> latest monthly
    section-16 (machinery & electrical, contains HS 8471/8542) and total
    exports summed over the five partners, with MoM/YoY. Periods are ROC
    years (add 1911). This is HS SECTION data, never HS4 chapter data."""
    rows = [row for row in csv.reader(io.StringIO(csv_text)) if row]
    header, data = rows[0], rows[1:]
    section16_cols = [i for i, h in enumerate(header)
                      if "/ 出口/ 16." in h]
    total_cols = [i for i, h in enumerate(header)
                  if h.rstrip().endswith("/ 出口/ 總計(千美元)")]
    if not section16_cols or not total_cols:
        raise ValueError("MOF HS-section CSV: section-16/total export "
                         "columns not found")
    monthly = {}
    for row in data:
        match = re.match(r"(\d+)年\s*(\d+)月", row[0].strip())
        if not match:
            continue
        period = f"{int(match.group(1)) + 1911}-{int(match.group(2)):02d}"
        monthly[period] = {
            "section16_exports_usd_thousand": sum(
                _mof_number(row[i]) or 0 for i in section16_cols),
            "total_exports_usd_thousand": sum(
                _mof_number(row[i]) or 0 for i in total_cols),
        }
    if not monthly:
        raise ValueError("MOF HS-section CSV: no monthly rows")
    periods = sorted(monthly)
    latest = periods[-1]
    year, month = int(latest[:4]), int(latest[5:7])
    prev = f"{year - (month == 1)}-{month - 1 or 12:02d}"
    yoy_period = f"{year - 1}-{month:02d}"

    def pct(now, before):
        return round((now / before - 1) * 100, 2) if before else None

    current = monthly[latest]
    return {"period": latest, **current,
            "section16_mom_pct": pct(
                current["section16_exports_usd_thousand"],
                monthly.get(prev, {}).get(
                    "section16_exports_usd_thousand")),
            "section16_yoy_pct": pct(
                current["section16_exports_usd_thousand"],
                monthly.get(yoy_period, {}).get(
                    "section16_exports_usd_thousand")),
            "partners_summed": len(section16_cols)}


def fetch_taiwan_mof(client, prior_period=None, today=None,
                     fetched_at_utc=None, url=MOF_HS_SECTION_URL):
    resp = client.get(url)
    if resp.status != 200:
        raise RuntimeError(f"Taiwan MOF HS-section export: "
                           f"HTTP {resp.status}")
    parsed = parse_mof_hs_section(resp.body.decode("utf-8-sig", "replace"))
    packets = []
    if prior_period is not None and parsed["period"] != prior_period:
        packets.append(build_packet(
            radar=RADAR, source_type="taiwan_mof_hs_section16_exports",
            entity_ticker="TAIWAN_MOF",
            event_date=(today or date.today()).isoformat(),
            source_url=url,
            verbatim_excerpt=(
                f"Taiwan MOF {parsed['period']} HS section 16 (machinery "
                f"& electrical, contains HS 8471/8542; section-level "
                f"proxy, NOT HS4 chapter data) exports US$"
                f"{parsed['section16_exports_usd_thousand'] / 1e6:,.2f}bn "
                f"across {parsed['partners_summed']} major partners, "
                f"MoM {parsed['section16_mom_pct']}%, "
                f"YoY {parsed['section16_yoy_pct']}%; total exports US$"
                f"{parsed['total_exports_usd_thousand'] / 1e6:,.2f}bn"),
            severity_hint="medium", fetched_at_utc=fetched_at_utc))
    return {"packets": packets, "state": {"taiwan_mof": parsed},
            "detail": {**parsed,
                       "hs4_chapter_status": "HS 8542/8471 chapter-level "
                       "endpoint not verified (customs portal "
                       "unreachable); HS section 16 proxy used and "
                       "labelled as such"}}


# --- GPU cloud prices -------------------------------------------------------------
def parse_gpu_prices(csv_text: str, models=GPU_MODELS) -> dict:
    """Median $/GPU-hr by model + row counts + latest date_checked."""
    rows = list(csv.DictReader(io.StringIO(csv_text)))
    medians = {}
    for model in models:
        prices = []
        for row in rows:
            if str(row.get("gpu", "")).strip() != model:
                continue
            try:
                prices.append(float(row["price_usd_per_gpu_hr"]))
            except (TypeError, ValueError, KeyError):
                continue
        if prices:
            medians[model] = {"median_usd_per_gpu_hr":
                              round(statistics.median(prices), 4),
                              "min": min(prices), "max": max(prices),
                              "count": len(prices)}
    dates = [str(r.get("date_checked", "")) for r in rows
             if r.get("date_checked")]
    return {"medians": medians, "rows": len(rows),
            "latest_date_checked": max(dates) if dates else None}


def fetch_gpu_prices(client, prior_medians=None, today=None,
                     fetched_at_utc=None, url=GPU_PRICES_URL):
    resp = client.get(url)
    if resp.status != 200:
        raise RuntimeError(f"gpu-cloud-prices CSV: HTTP {resp.status}")
    parsed = parse_gpu_prices(resp.body.decode("utf-8", "replace"))
    if not parsed["medians"]:
        raise RuntimeError("gpu-cloud-prices CSV: no tracked GPU models")
    packets = []
    if prior_medians is not None and \
            prior_medians != parsed["medians"]:
        summary = ", ".join(
            f"{model} median ${v['median_usd_per_gpu_hr']}/GPU-hr "
            f"(n={v['count']})"
            for model, v in sorted(parsed["medians"].items()))
        packets.append(build_packet(
            radar=RADAR, source_type="gpu_cloud_price_medians",
            entity_ticker="GPU_CLOUD",
            event_date=parsed["latest_date_checked"]
            or (today or date.today()).isoformat(),
            source_url=url,
            verbatim_excerpt=("GPU cloud price medians "
                              "(hundredthrun/gpu-cloud-prices, single-"
                              f"maintainer source): {summary}"),
            severity_hint="low", fetched_at_utc=fetched_at_utc))
    return {"packets": packets,
            "state": {"gpu_price_medians": parsed["medians"]},
            "detail": parsed}


# --- EDGAR infra: submissions + XBRL concepts --------------------------------------
def parse_company_concept(payload: dict) -> dict | None:
    """Latest USD fact (by period end, then filed date) from a
    companyconcept payload."""
    facts = payload.get("units", {}).get("USD", [])
    usable = [f for f in facts if f.get("end") and f.get("val") is not None]
    if not usable:
        return None
    latest = max(usable, key=lambda f: (f["end"], f.get("filed", "")))
    return {"end": latest["end"], "val": latest["val"],
            "form": latest.get("form"), "filed": latest.get("filed"),
            "fp": latest.get("fp"), "frame": latest.get("frame")}


def fetch_edgar_infra(client, entities, prior_state=None,
                      fetched_at_utc=None):
    """Submissions packets + XBRL concept deltas for infra tickers with
    CIKs. Baseline records filing URLs and concept facts, emits none.
    Entities marked no_edgar (IFX/2454.TW/005930.KS) are skipped and
    listed. Missing concepts are detail, not errors."""
    baseline = prior_state is None
    prior_state = prior_state or {}
    ciks = fetch_ticker_ciks(client)
    packets, errors = [], []
    current_urls, current_concepts = [], {}
    checked, skipped_no_edgar, missing_concepts = [], [], []
    for ticker, cfg in entities.items():
        if cfg.get("no_edgar"):
            skipped_no_edgar.append(ticker)
            continue
        cik = cfg.get("cik") or ciks.get(ticker)
        if not cik:
            errors.append(f"{ticker}: no CIK in SEC company_tickers")
            continue
        try:
            payload = fetch_submissions(client, cik)
        except Exception as exc:
            errors.append(f"{ticker}: {exc}")
            continue
        checked.append(ticker)
        for packet in parse_submissions(
                payload, radar=RADAR, ticker=ticker,
                fetched_at_utc=fetched_at_utc):
            current_urls.append(packet["source_url"])
            if not baseline and packet["source_url"] not in \
                    set(prior_state.get("edgar_filing_urls", [])):
                packets.append(build_packet(
                    radar=RADAR, source_type="sec_edgar_infra_filing",
                    entity_ticker=ticker,
                    event_date=packet["event_date"],
                    source_url=packet["source_url"],
                    verbatim_excerpt=packet["verbatim_excerpt"],
                    severity_hint=packet["severity_hint"],
                    fetched_at_utc=fetched_at_utc))
        current_concepts[ticker] = {}
        for concept in EDGAR_CONCEPTS:
            resp = client.get(CONCEPT_URL.format(
                cik=str(int(cik)).zfill(10), concept=concept))
            if resp.status != 200:
                missing_concepts.append(f"{ticker}:{concept} "
                                        f"HTTP {resp.status}")
                continue
            fact = parse_company_concept(
                json.loads(resp.body.decode("utf-8")))
            if fact is None:
                missing_concepts.append(f"{ticker}:{concept} no USD facts")
                continue
            current_concepts[ticker][concept] = fact
            prior_fact = prior_state.get("edgar_concepts", {}) \
                .get(ticker, {}).get(concept)
            if not baseline and prior_fact != fact:
                packets.append(build_packet(
                    radar=RADAR, source_type="sec_edgar_xbrl_concept",
                    entity_ticker=ticker, event_date=fact["filed"]
                    or fact["end"],
                    source_url=CONCEPT_URL.format(
                        cik=str(int(cik)).zfill(10), concept=concept),
                    verbatim_excerpt=(
                        f"{ticker} us-gaap:{concept} = US$"
                        f"{fact['val']:,} for period ending {fact['end']} "
                        f"({fact['form']} filed {fact['filed']})"),
                    severity_hint="medium",
                    fetched_at_utc=fetched_at_utc))
    return {"packets": packets,
            "state": {"edgar_filing_urls": sorted(set(current_urls)),
                      "edgar_concepts": current_concepts},
            "detail": {"tickers_checked": checked,
                       "skipped_no_edgar": skipped_no_edgar,
                       "missing_concepts": missing_concepts,
                       "gap": "SPV/debt structure and D&A useful-life "
                              "filing-text scan not implemented"},
            "errors": errors}
