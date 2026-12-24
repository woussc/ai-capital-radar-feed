"""Offline fixture tests: Sunday rollup + semantic diff + health gate."""
import json
from datetime import datetime, timezone
from pathlib import Path

from src.core.alce_packet import build_packet
from src.rollup import buy_zone_rows, build_rollup, render_digest
from src.semantic_diff import normalize, semantic_equal, unexpected_failures

ROOT = Path(__file__).resolve().parent.parent
NOW = datetime(2026, 12, 27, 12, 30, tzinfo=timezone.utc)


def _packet(ticker="PANW", fetched="2026-12-26T00:00:00+00:00",
            excerpt="CVE example. Due date: 2026-12-30"):
    return build_packet(radar="ai_cybersecurity",
                        source_type="cisa_kev_p0_candidate",
                        entity_ticker=ticker, event_date="2026-12-26",
                        source_url="https://nvd.nist.gov/vuln/detail/CVE-1",
                        verbatim_excerpt=excerpt, severity_hint="high",
                        fetched_at_utc=fetched)


def _fixture_root(tmp_path):
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "watchlists.yaml").write_text(
        (ROOT / "config" / "watchlists.yaml").read_text())
    for dirname in ("ai_cyber", "ai_biopharma", "ai_energy", "ai_infra"):
        (tmp_path / "data" / dirname).mkdir(parents=True)
    recent, old = _packet(), _packet(
        ticker="FTNT", fetched="2026-12-01T00:00:00+00:00",
        excerpt="old packet")
    (tmp_path / "data" / "ai_cyber" / "deltas.jsonl").write_text(
        json.dumps(recent) + "\n" + json.dumps(recent) + "\n"
        + json.dumps(old) + "\n")
    snapshot = {"radar": "ai_energy_grid", "health": {
        "feeds_ok": ["pjm_queue"], "http_429_count": 2,
        "feeds_failed": [{"feed": "eia_860m",
                          "error": "DEGRADED: bot wall"}],
        "feed_detail": {}}}
    (tmp_path / "data" / "ai_energy" / "latest_snapshot.json").write_text(
        json.dumps(snapshot))
    return tmp_path


def test_rollup_window_dedupe_and_health(tmp_path):
    root = _fixture_root(tmp_path)
    rollup = build_rollup(root=root, days=7, closes={"PANW": 400.0},
                          now=NOW)
    assert rollup["delta_count"] == 1  # old excluded, duplicate deduped
    assert rollup["duplicate_delta_hashes_in_window"] == 1
    assert rollup["deltas_by_radar"] == {"ai_cybersecurity": 1}
    assert rollup["http_429_count_latest"] == 2
    assert rollup["unexpected_feed_failures"] == []  # EIA DEGRADED expected
    digest = render_digest(rollup)
    assert "Sunday rollup" in digest and "PANW" in digest


def test_buy_zone_rows_30_unique_and_no_data():
    import yaml
    watchlists = yaml.safe_load(
        (ROOT / "config" / "watchlists.yaml").read_text())["radars"]
    rows = buy_zone_rows(watchlists, {"MSFT": 415.0, "ETN": 320.0,
                                      "NVDA": 100.0})
    assert len(rows) == 30
    by_ticker = {r["ticker"]: r for r in rows}
    assert by_ticker["MSFT"]["status"] == "IN BUY ZONE"
    assert by_ticker["MSFT"]["radars"] == ["ai_cybersecurity",
                                           "ai_infrastructure"]
    assert by_ticker["ETN"]["status"] == "NEAR ZONE"  # 320 <= 305*1.05
    assert by_ticker["PANW"]["status"] == "NO DATA"
    assert rows[0]["status"] == "IN BUY ZONE"


def test_semantic_equal_ignores_timestamps_only():
    before = json.dumps({"generated_at_utc": "2026-12-24T00:00:00+00:00",
                         "packet_count": 1,
                         "packets": [{**_packet(),
                                      "fetched_at_utc": "2026-12-24"}],
                         "health": {"http_telemetry": {"requests": 3}}})
    after = json.dumps({"generated_at_utc": "2026-12-25T00:00:00+00:00",
                        "packet_count": 1,
                        "packets": [{**_packet(),
                                     "fetched_at_utc": "2026-12-25"}],
                        "health": {"http_telemetry": {"requests": 99}}})
    assert semantic_equal("latest_snapshot.json", before, after)
    changed = json.loads(after)
    changed["packet_count"] = 2
    assert not semantic_equal("latest_snapshot.json", before,
                              json.dumps(changed))
    assert not semantic_equal("state.json", None, after)  # new file
    assert normalize({"updated_at_utc": "x", "a": 1}) == {"a": 1}
    assert semantic_equal("latest_digest.md",
                          "Generated: 2026-12-24\nPackets: 1\n",
                          "Generated: 2026-12-25\nPackets: 1\n")


def test_health_gate_expected_fallbacks():
    health = {
        "ai_energy_grid": {"feeds_failed": [
            {"feed": "eia_860m", "error": "DEGRADED: bot wall"}],
            "feed_detail": {}},
        "ai_biopharma": {"feeds_failed": [
            {"feed": "biorxiv", "error": "genomics: HTTP 500"}],
            "feed_detail": {"biorxiv": {"papers_scanned": 136}}},
        "ai_cybersecurity": {"feeds_failed": [
            {"feed": "sec_8k_item105", "error": "HTTP 403"}],
            "feed_detail": {}},
    }
    unexpected = unexpected_failures(health)
    assert [(u["radar"], u["feed"]) for u in unexpected] == [
        ("ai_cybersecurity", "sec_8k_item105")]
    # bioRxiv total failure (nothing scanned) is NOT an expected fallback.
    health["ai_biopharma"]["feed_detail"]["biorxiv"]["papers_scanned"] = 0
    assert len(unexpected_failures(health)) == 2


def test_http_client_cache_returns_decompressed_on_304():
    import gzip as gz

    from src.core.http_client import HttpClient
    body = gz.compress(b'{"ok": true}')
    calls = []

    def opener(url, headers):
        calls.append(headers)
        if len(calls) == 1:
            return 200, {"ETag": '"v1"', "Content-Encoding": "gzip"}, body
        assert headers.get("If-None-Match") == '"v1"'
        return 304, {}, b""

    client = HttpClient(max_rps=0)
    first = client.get("https://example.com/x.json", opener=opener)
    second = client.get("https://example.com/x.json", opener=opener)
    assert first.body == second.body == b'{"ok": true}'
    assert second.from_cache


def test_nan_close_is_no_data_not_above_target():
    import yaml
    watchlists = yaml.safe_load(
        (ROOT / "config" / "watchlists.yaml").read_text())["radars"]
    rows = buy_zone_rows(watchlists, {"PANW": float("nan")})
    assert {r["ticker"]: r for r in rows}["PANW"]["status"] == "NO DATA"
