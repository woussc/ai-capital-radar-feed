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
