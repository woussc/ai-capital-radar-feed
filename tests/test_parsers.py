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
