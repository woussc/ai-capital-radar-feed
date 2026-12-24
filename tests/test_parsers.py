"""Offline fixture tests: EDGAR parser, price alerts, delta store, HTTP cache."""
import json

from src.core.delta_store import DeltaStore, content_hash
from src.core.http_client import HttpClient
from src.core.price_alerts import ABOVE, IN_ZONE, NEAR_ZONE, evaluate, evaluate_watchlist
from src.feeds.sec_edgar import cik10, filing_url, parse_company_tickers, parse_submissions

EDGAR_FIXTURE = {
    "cik": 1327567,
    "name": "PALO ALTO NETWORKS INC",
    "filings": {"recent": {
        "form": ["8-K", "10-Q", "4", "10-K"],
        "filingDate": ["2026-12-18", "2026-12-05", "2026-12-01", "2026-09-03"],
        "accessionNumber": ["0001327567-26-000101", "0001327567-26-000099",
                            "0001327567-26-000098", "0001327567-26-000080"],
        "primaryDocument": ["panw-20261218.htm", "panw-20261031.htm",
                            "wf-form4.xml", "panw-20260731.htm"],
        "items": ["2.02,9.01", "", "", ""],
        "primaryDocDescription": ["8-K", "10-Q", "4", "10-K"],
    }},
}


def test_edgar_parser_filters_forms_and_builds_urls():
    packets = parse_submissions(EDGAR_FIXTURE, radar="ai_cybersecurity",
                                ticker="PANW", fetched_at_utc="2026-12-23T00:00:00+00:00")
    assert [p["event_date"] for p in packets] == ["2026-12-18", "2026-12-05", "2026-09-03"]
    first = packets[0]
    assert first["source_url"] == (
        "https://www.sec.gov/Archives/edgar/data/1327567/"
        "000132756726000101/panw-20261218.htm")
    assert "Items: 2.02,9.01" in first["verbatim_excerpt"]
    assert first["severity_hint"] == "high"
    assert all(p["delta_hash"] for p in packets)
    assert len({p["delta_hash"] for p in packets}) == 3


def test_cik_and_ticker_map():
    assert cik10(320193) == "0000320193"
    assert filing_url(320193, "0000320193-26-000001", "a.htm").endswith(
        "/320193/000032019326000001/a.htm")
    payload = {"0": {"cik_str": 320193, "ticker": "AAPL"},
               "1": {"cik_str": 789019, "ticker": "MSFT"}}
    assert parse_company_tickers(payload) == {"AAPL": "0000320193",
                                              "MSFT": "0000789019"}


def test_price_alert_bands():
    assert evaluate(410.00, 410.00)["status"] == IN_ZONE
    assert evaluate(400.00, 410.00)["status"] == IN_ZONE
    assert evaluate(430.50, 410.00)["status"] == NEAR_ZONE   # exactly +5%
    assert evaluate(430.51, 410.00)["status"] == ABOVE
    assert evaluate(451.00, 410.00)["distance_pct"] == 10.0
    rows = evaluate_watchlist({"PANW": 410.0, "CRWD": 205.0}, {"PANW": 405.0})
    assert rows[0]["status"] == "NO DATA" and rows[0]["ticker"] == "CRWD"
    assert rows[1]["status"] == IN_ZONE


def test_delta_store_dedupes_and_persists(tmp_path):
    path = tmp_path / "seen_hashes.json"
    store = DeltaStore(path)
    packets = [{"delta_hash": content_hash("a")}, {"delta_hash": content_hash("b")}]
    assert len(store.filter_new(packets)) == 2
    store.mark_seen([packets[0]["delta_hash"]])
    store.save()
    reloaded = DeltaStore(path)
    assert [p["delta_hash"] for p in reloaded.filter_new(packets)] == [
        packets[1]["delta_hash"]]
    assert json.loads(path.read_text())["seen"] == [packets[0]["delta_hash"]]


def test_http_client_etag_cache_and_telemetry():
    calls = []

    def opener(url, headers):
        calls.append(dict(headers))
        if headers.get("If-None-Match") == '"v1"':
            return 304, {}, b""
        return 200, {"ETag": '"v1"'}, b"payload"

    client = HttpClient(max_rps=0, backoff_base=0)
    assert client.get("https://example.test/x", opener=opener).body == b"payload"
    second = client.get("https://example.test/x", opener=opener)
    assert second.from_cache and second.body == b"payload"
    assert calls[1]["If-None-Match"] == '"v1"'
    assert client.telemetry["cache_hits"] == 1


def test_http_client_retries_then_succeeds():
    attempts = {"n": 0}

    def opener(url, headers):
        attempts["n"] += 1
        if attempts["n"] < 3:
            return 503, {}, b"busy"
        return 200, {}, b"ok"

    client = HttpClient(max_rps=0, backoff_base=0, max_retries=3)
    assert client.get("https://example.test/y", opener=opener).body == b"ok"
    assert client.telemetry["non_200"] == 2
    assert client.telemetry["retries"] == 2


# --- Phase 2 fixtures -------------------------------------------------------
from datetime import date as _date

from src.core.names import load_entity_map
from src.feeds.ai_biopharma import (diff_studies, parse_biorxiv_atom,
                                    parse_biorxiv_json, parse_openfda,
                                    parse_pubmed, parse_studies)
from src.feeds.ai_cyber import (filter_item_105, is_item_105, parse_fedramp,
                                parse_kev, parse_stix_release)

ENTITIES = load_entity_map()
FETCHED = "2026-12-24T00:00:00+00:00"

KEV_FIXTURE = {"catalogVersion": "2026.12.23", "count": 4, "vulnerabilities": [
    {"cveID": "CVE-2026-1", "vendorProject": "ServiceNow", "product": "Now",
     "dateAdded": "2026-12-22", "shortDescription": "RCE in Now.",
     "dueDate": "2027-01-12"},
    {"cveID": "CVE-2026-2", "vendorProject": "Microsoft", "product": "Windows",
     "dateAdded": "2026-01-05", "shortDescription": "Old tracked entry.",
     "dueDate": "2026-01-26"},
    {"cveID": "CVE-2026-3", "vendorProject": "Acme", "product": "Widget",
     "dateAdded": "2026-12-23", "shortDescription": "Untracked vendor.",
     "dueDate": "2027-01-13"},
    {"cveID": "CVE-2026-4", "vendorProject": "Fortinet", "product": "FortiOS",
     "dateAdded": "2026-12-20", "shortDescription": "Auth bypass.",
     "dueDate": "2027-01-10"},
]}


def test_kev_baseline_backfill_only_recent_tracked():
    packets, ids, matched = parse_kev(
        KEV_FIXTURE, ENTITIES["cyber"], prior_cve_ids=None,
        today=_date(2026, 12, 24), fetched_at_utc=FETCHED)
    assert matched == 3
    assert ids == ["CVE-2026-1", "CVE-2026-2", "CVE-2026-3", "CVE-2026-4"]
    assert [(p["entity_ticker"], p["source_type"]) for p in packets] == [
        ("NOW", "cisa_kev_p0_candidate"), ("FTNT", "cisa_kev_p0_candidate")]
    assert "RCE in Now." in packets[0]["verbatim_excerpt"]
    assert "Due date: 2027-01-12" in packets[0]["verbatim_excerpt"]


def test_kev_diff_emits_only_new_tracked():
    packets, _, _ = parse_kev(
        KEV_FIXTURE, ENTITIES["cyber"],
        prior_cve_ids={"CVE-2026-1", "CVE-2026-2", "CVE-2026-3"},
        today=_date(2026, 12, 24), fetched_at_utc=FETCHED)
    assert [p["entity_ticker"] for p in packets] == ["FTNT"]
    packets, _, _ = parse_kev(
        KEV_FIXTURE, ENTITIES["cyber"],
        prior_cve_ids={"CVE-2026-1", "CVE-2026-2", "CVE-2026-3", "CVE-2026-4"},
        today=_date(2026, 12, 24), fetched_at_utc=FETCHED)
    assert packets == []


def _edgar_8k(items_list):
    n = len(items_list)
    return {"cik": 1327567, "filings": {"recent": {
        "form": ["8-K"] * n,
        "filingDate": ["2026-12-20"] * n,
        "accessionNumber": [f"0001327567-26-00010{i}" for i in range(n)],
        "primaryDocument": [f"doc{i}.htm" for i in range(n)],
        "items": items_list,
        "primaryDocDescription": ["8-K"] * n,
    }}}


def test_item_105_detection():
    assert is_item_105("1.05") and is_item_105("1.05,9.01")
    assert not is_item_105("2.02,9.01") and not is_item_105("")
    packets = filter_item_105(
        _edgar_8k(["1.05", "2.02,9.01", "1.05,9.01"]), "PANW",
        fetched_at_utc=FETCHED)
    assert len(packets) == 2
    assert all(p["source_type"] == "sec_8k_item105_p0_candidate"
               and p["severity_hint"] == "high" for p in packets)


def test_stix_release_baseline_and_change():
    payload = {"tag_name": "v20.2", "name": "ATT&CK version 20.2",
               "published_at": "2026-12-23T18:08:41Z",
               "html_url": "https://github.com/mitre-attack/attack-stix-data/releases/tag/v20.2"}
    packets, tag = parse_stix_release(payload, prior_tag=None,
                                      fetched_at_utc=FETCHED)
    assert packets == [] and tag == "v20.2"
    packets, _ = parse_stix_release(payload, prior_tag="v20.1",
                                    fetched_at_utc=FETCHED)
    assert len(packets) == 1 and packets[0]["event_date"] == "2026-12-23"
    packets, _ = parse_stix_release(payload, prior_tag="v20.2",
                                    fetched_at_utc=FETCHED)
    assert packets == []


FEDRAMP_FIXTURE = {"meta": {"last_change": "2026-12-01T00:00:00Z"},
                   "data": {"Products": [
                       {"id": "FR1", "csp": "Okta", "cso": "Okta for Government",
                        "status": "FedRAMP Authorized",
                        "auth_date": "2024-01-01T00:00:00Z"},
                       {"id": "FR2", "csp": "Acme", "cso": "Widget",
                        "status": "FedRAMP Authorized"},
                   ]}}


def test_fedramp_baseline_and_status_change():
    packets, current = parse_fedramp(FEDRAMP_FIXTURE, ENTITIES["cyber"],
                                     prior_products=None,
                                     fetched_at_utc=FETCHED)
    assert packets == [] and list(current) == ["FR1"]
    changed = json.loads(json.dumps(FEDRAMP_FIXTURE))
    changed["data"]["Products"][0]["status"] = "FedRAMP Ready"
    packets, _ = parse_fedramp(changed, ENTITIES["cyber"],
                               prior_products=current, fetched_at_utc=FETCHED)
    assert len(packets) == 1
    assert packets[0]["entity_ticker"] == "OKTA"
    assert "FedRAMP Authorized -> FedRAMP Ready" in packets[0]["verbatim_excerpt"]


def _study(nct, sponsor, status, phases, pcd, updated="2026-12-20"):
    return {"protocolSection": {
        "identificationModule": {"nctId": nct, "briefTitle": f"Trial {nct}"},
        "statusModule": {"overallStatus": status,
                         "primaryCompletionDateStruct": {"date": pcd},
                         "lastUpdatePostDateStruct": {"date": updated}},
        "sponsorCollaboratorsModule": {"leadSponsor": {"name": sponsor}},
        "designModule": {"phases": phases}}}


def test_clinicaltrials_parse_and_diff():
    payload = {"studies": [
        _study("NCT1", "Recursion Pharmaceuticals, Inc.", "RECRUITING",
               ["PHASE1"], "2027-06"),
        _study("NCT2", "Acme Bio", "RECRUITING", ["PHASE2"], "2027-06"),
    ]}
    current = parse_studies(payload, ENTITIES["biopharma"])
    assert list(current) == ["NCT1"] and current["NCT1"]["ticker"] == "RXRX"
    assert diff_studies(None, current, FETCHED) == []  # baseline
    prior = {"NCT1": {**current["NCT1"], "status": "RECRUITING",
                      "phases": ["PHASE1"],
                      "primary_completion_date": "2027-01-15"}}
    moved = {"NCT1": {**current["NCT1"], "status": "SUSPENDED",
                      "phases": ["PHASE2"],
                      "primary_completion_date": "2027-06"}}
    packets = diff_studies(prior, moved, FETCHED)
    assert len(packets) == 1 and packets[0]["severity_hint"] == "high"
    excerpt = packets[0]["verbatim_excerpt"]
    assert "RECRUITING -> SUSPENDED" in excerpt
    assert "PHASE1 -> PHASE2" in excerpt
    assert "slip" in excerpt
    # <=30 day slip alone emits nothing
    small = {"NCT1": {**current["NCT1"],
                      "primary_completion_date": "2027-02-01"}}
    prior_small = {"NCT1": {**current["NCT1"],
                            "primary_completion_date": "2027-01-15"}}
    assert diff_studies(prior_small, small, FETCHED) == []


def test_openfda_approval_and_enforcement():
    drugs = {"results": [{"application_number": "NDA123",
                          "sponsor_name": "ELI LILLY AND CO",
                          "products": [{"brand_name": "EXAMPLE"}],
                          "submissions": [
                              {"submission_type": "ORIG",
                               "submission_number": "1",
                               "submission_status": "AP",
                               "submission_status_date": "20261201"},
                              {"submission_type": "SUPPL",
                               "submission_number": "2",
                               "submission_status": "TA",
                               "submission_status_date": "20261202"}]}]}
    packets, seen = parse_openfda(drugs, "drugsfda", "LLY", prior_seen=None,
                                  fetched_at_utc=FETCHED)
    assert packets == [] and seen == ["NDA123:ORIG1:20261201"]
    packets, _ = parse_openfda(drugs, "drugsfda", "LLY", prior_seen=set(),
                               fetched_at_utc=FETCHED)
    assert len(packets) == 1 and packets[0]["event_date"] == "2026-12-01"
    enforcement = {"results": [{"recall_number": "D-1-2027",
                                "classification": "Class I",
                                "recalling_firm": "Eli Lilly and Company",
                                "product_description": "Tablets",
                                "reason_for_recall": "Impurity",
                                "report_date": "20261210"}]}
    packets, seen = parse_openfda(enforcement, "enforcement", "LLY",
                                  prior_seen=set(), fetched_at_utc=FETCHED)
    assert seen == ["D-1-2027"] and packets[0]["severity_hint"] == "high"


def test_biorxiv_atom_and_json_tier4():
    atom = """<?xml version="1.0"?>
    <feed xmlns="http://www.w3.org/2005/Atom">
      <entry><title>Protein language model for drug discovery</title>
        <summary>Abstract.</summary>
        <link href="https://www.biorxiv.org/content/10.1101/2026.12.01.1"/>
        <published>2026-12-01T00:00:00Z</published></entry>
      <entry><title>Unrelated geology</title><summary>Rocks.</summary>
        <link href="https://www.biorxiv.org/content/10.1101/2026.12.01.2"/>
        <published>2026-12-01T00:00:00Z</published></entry>
    </feed>"""
    packets, seen = parse_biorxiv_atom(
        atom, ENTITIES["biopharma"], ["protein language model"],
        prior_seen=set(), fetched_at_utc=FETCHED)
    assert len(packets) == 1
    assert packets[0]["source_type"] == "biorxiv_tier4_preprint"
    assert packets[0]["severity_hint"] == "low"
    payload = {"collection": [{"title": "Recursion Pharmaceuticals platform",
                               "abstract": "", "authors": "A B",
                               "doi": "10.1101/2026.12.02.1",
                               "date": "2026-12-02"}]}
    packets, seen = parse_biorxiv_json(payload, ENTITIES["biopharma"], [],
                                       prior_seen=set(), fetched_at_utc=FETCHED)
    assert packets[0]["entity_ticker"] == "RXRX" and seen


def test_pubmed_parse():
    esearch = {"esearchresult": {"idlist": ["12345"]}}
    esummary = {"result": {"12345": {"title": "AI drug discovery review",
                                     "pubdate": "2026 Dec 5"}}}
    packets, seen = parse_pubmed(esearch, esummary, ENTITIES["biopharma"],
                                 prior_seen=set(), fetched_at_utc=FETCHED)
    assert seen == ["12345"]
    assert packets[0]["source_type"] == "pubmed_tier4_literature"
    assert packets[0]["event_date"] == "2026-12-05"


def test_http_client_429_telemetry():
    client = HttpClient(max_rps=0, backoff_base=0, max_retries=1)
    resp = client.get("https://example.test/limited",
                      opener=lambda url, headers: (429, {}, b"slow down"))
    assert resp.status == 429
    assert client.telemetry["http_429_count"] == 2


# --- Phase 3 fixtures ---------------------------------------------------------
from datetime import date as _date

from src.feeds import ai_energy, ai_infra


def test_haircut_exact_and_queue_aggregate_firm_soft():
    assert ai_energy.apply_haircut(1000) == 130.0
    assert ai_energy.apply_haircut(333.33) == 43.33
    assert ai_energy.apply_haircut(0) == 0.0
    records = [ai_energy.queue_record("A", "Active/Final Agreement",
                                      "Solar", 1000, firm=True),
               ai_energy.queue_record("B", "Active/Phase 1", "Wind",
                                      500, firm=False)]
    assert all(r["haircut_mw"] == ai_energy.apply_haircut(r["raw_mw"])
               for r in records)
    agg = ai_energy.aggregate_queue(records)
    assert agg["raw_mw"] == 1500 and agg["firm_backlog_mw"] == 1000
    assert agg["soft_slot_mw"] == 500 and agg["haircut_mw"] == 195.0
    assert agg["firm_haircut_mw"] == 130.0
    assert agg["soft_haircut_mw"] == 65.0


PJM_FIXTURE = b"""<?xml version="1.0"?><Projects>
<Project><ProjectNumber>AA1-1</ProjectNumber><Cycle>TC2</Cycle>
<Stage>Final Agreement</Stage><Status>Active</Status><Fuel>Solar</Fuel>
<MWO>120</MWO><MWEnergy>100</MWEnergy><MWCapacity>90</MWCapacity></Project>
<Project><ProjectNumber>AA1-2</ProjectNumber><Cycle>C01</Cycle>
<Stage>Phase 1</Stage><Status>Active</Status><Fuel>Storage</Fuel>
<MWEnergy>50</MWEnergy></Project>
<Project><ProjectNumber>AA1-3</ProjectNumber><Stage>Phase 1</Stage>
<Status>Withdrawn</Status><Fuel>Wind</Fuel><MWEnergy>999</MWEnergy></Project>
<Project><ProjectNumber>AA1-4</ProjectNumber><Stage>Final Agreement</Stage>
<Status>Active</Status><Fuel>Gas</Fuel><MWEnergy>10</MWEnergy>
<ActualInServiceDate>1/1/2026</ActualInServiceDate></Project>
</Projects>"""


def test_pjm_xml_parse_excludes_withdrawn_and_operational():
    records, excluded = ai_energy.parse_pjm_xml(PJM_FIXTURE)
    assert [r["id"] for r in records] == ["AA1-1", "AA1-2"]
    assert excluded == 2
    assert records[0]["firm"] is True and records[0]["raw_mw"] == 100
    assert records[1]["firm"] is False
    agg = ai_energy.aggregate_queue(records)
    assert agg["haircut_mw"] == 19.5


def test_ercot_xlsx_parse_firm_soft_and_exclusions():
    import io as _io
    import openpyxl
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Project Details - Large Gen"
    ws.append(["GIM Project Details - Large Generators"])
    ws.append(["INR", "Project Name", "GIM Study Phase",
               "Interconnecting Entity", "POI Location", "County",
               "CDR Reporting Zone", "Projected COD", "Fuel", "Technology",
               "Capacity (MW)", "x", "y", "a", "b", "c", "d", "e",
               "IA Signed", "f", "g", "h", "i", "j", "k", "l", "m", "n",
               "Approved for Energization",
               "Approved for Synchronization", "Comment"])
    base = [None] * 31
    row = list(base); row[0] = "26INR0001"; row[2] = "FIS Completed, IA"
    row[8] = "SOL"; row[10] = 200; row[18] = "2026-01-01"
    ws.append(row)
    row = list(base); row[0] = "26INR0002"; row[2] = "SS Started"
    row[8] = "WIN"; row[10] = 100
    ws.append(row)
    row = list(base); row[0] = "26INR0003"; row[8] = "GAS"; row[10] = 50
    row[29] = "2026-06-01"
    ws.append(row)
    row = list(base); row[0] = "26INR0004"; row[8] = "OTH"; row[10] = -5
    ws.append(row)
    buf = _io.BytesIO(); wb.save(buf)
    records, excluded = ai_energy.parse_ercot_xlsx(buf.getvalue())
    assert [r["id"] for r in records] == ["26INR0001", "26INR0002"]
    assert excluded == 2
    assert records[0]["firm"] is True and records[1]["firm"] is False
    assert ai_energy.aggregate_queue(records)["haircut_mw"] == 39.0


def _ferc_hit(accession, category, filed, dockets):
    return {"acesssionNumber": accession, "category": category,
            "filedDate": filed, "issuedDate": filed,
            "docketNumbers": dockets, "description": f"Doc {accession}",
            "classTypes": [{"documentClass": "Order",
                            "documentType": "Order on Rehearing"}]}


def test_ferc_baseline_backfill_issuance_only_and_family_filter():
    hits = [_ferc_hit("20261217-3000", "Issuance", "12/17/2026",
                      ["EL25-49-003"]),
            _ferc_hit("20261216-5000", "Submittal", "12/16/2026",
                      ["RM26-4-000", "ER27-531-000"]),
            _ferc_hit("20251001-3000", "Issuance", "10/01/2026",
                      ["EL27-21-000"]),
            _ferc_hit("20261217-3001", "Issuance", "12/17/2026",
                      ["ER27-531-000"])]
    packets, accessions, matched = ai_energy.parse_ferc_hits(
        hits, ["RM26-4", "EL25-49", "EL27-21"], prior_accessions=None,
        today=_date(2026, 12, 24), backfill_days=30,
        fetched_at_utc="2026-12-24T00:00:00+00:00")
    assert matched == 3  # successor-only hit dropped
    assert [p["source_type"] for p in packets] == [
        "ferc_issuance_p0_candidate"]
    assert packets[0]["entity_ticker"] == "FERC_EL25_49"
    packets2, _, _ = ai_energy.parse_ferc_hits(
        hits, ["RM26-4", "EL25-49", "EL27-21"],
        prior_accessions=set(accessions), today=_date(2026, 12, 24),
        fetched_at_utc="2026-12-24T00:00:00+00:00")
    assert packets2 == []


def test_eia_index_and_nrc_page_parse():
    html = ('<a href="/electricity/data/eia860m/xls/'
            'december_generator2026.xlsx">Dec</a>'
            '<a href="/electricity/data/eia860m/archive/xls/'
            'october_generator2026.xlsx">Oct</a>')
    assert ai_energy.parse_eia_index(html)[0].endswith(
        "december_generator2026.xlsx")
    page = ai_energy.parse_nrc_page(
        "<html><body><p>NuScale Power, LLC application</p>"
        "<p>Page Last Reviewed/Updated Tuesday</p></body></html>",
        "NuScale Power")
    assert page["content_hash"] and page["status_lines"]


def test_tsmc_revenue_doc_parse():
    doc = ("<p>revenue for November 2026 was approximately NT$561.91 "
           "billion, a decrease of 4.3 percent from October 2026 and an "
           "increase of 63.5 percent from November 2025.</p>")
    parsed = ai_infra.parse_tsmc_revenue_doc(doc)
    assert parsed == {"period": "2026-11", "revenue_nt_billion": 561.91,
                      "mom_pct": -4.3, "yoy_pct": 63.5}
    assert ai_infra.parse_tsmc_revenue_doc("<p>nothing</p>") is None


def test_mof_hs_section_parse_roc_period_and_section16():
    header = ("國家別,美國/ 出口/ 總計(千美元),美國/ 出口/ 16.機械及電機設備(千美元),"
              "日本/ 出口/ 總計(千美元),日本/ 出口/ 16.機械及電機設備(千美元)")
    csv_text = "\n".join([header,
                          "114年 11月,1000,800,500,300",
                          "115年 10月,1100,900,600,350",
                          "115年 11月,1200,990,700,410", ""])
    parsed = ai_infra.parse_mof_hs_section(csv_text)
    assert parsed["period"] == "2026-11"
    assert parsed["section16_exports_usd_thousand"] == 1400
    assert parsed["total_exports_usd_thousand"] == 1900
    assert parsed["section16_yoy_pct"] == round((1400 / 1100 - 1) * 100, 2)


def test_gpu_prices_medians():
    csv_text = ("provider,gpu,price_usd_per_gpu_hr,date_checked\n"
                "a,H100,2.0,2026-12-22\nb,H100,3.0,2026-12-22\n"
                "c,H100,10.0,2026-12-20\nd,B200,5.0,2026-12-22\n"
                "e,A100,1.0,2026-12-22\n")
    parsed = ai_infra.parse_gpu_prices(csv_text)
    assert parsed["medians"]["H100"]["median_usd_per_gpu_hr"] == 3.0
    assert parsed["medians"]["B200"]["count"] == 1
    assert "A100" not in parsed["medians"]


def test_edgar_concept_latest_fact():
    payload = {"units": {"USD": [
        {"end": "2026-06-30", "val": 100, "form": "10-Q",
         "filed": "2026-07-30"},
        {"end": "2026-09-30", "val": 250, "form": "10-Q",
         "filed": "2026-10-30"},
        {"end": "2026-09-30", "val": 240, "form": "10-Q",
         "filed": "2026-10-29"}]}}
    fact = ai_infra.parse_company_concept(payload)
    assert fact["val"] == 250 and fact["end"] == "2026-09-30"
    assert ai_infra.parse_company_concept({"units": {}}) is None
