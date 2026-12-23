# AI Capital Radar Feeds

Deterministic Tier 1 feed ingestion for four AI Capital Radars:
AI Infrastructure, AI Energy & Grid, AI & Cybersecurity, AI BioPharma.

Standalone public repo. Snapshots commit to `main` for review — no email
sending anywhere, no secrets committed. Macro/central-bank work stays in
`woussc/Loopagent` (Module 05); nothing from that repo lives here.

## Phase 1 (this scaffold)

- `config/watchlists.yaml` — tracked tickers + 30 unique Target Buy Zone
  levels across the 4 radars (32 entries; ETN/MSFT shared).
  **Sync status: unverified against Google Sheets** — levels transcribed
  from the Phase 1 handoff ticket on 2026-12-23 because the Sheets
  connector was not connected. Re-verify before trusting a level.
- `src/core/http_client.py` — retry/backoff, <=5 req/sec rate limit,
  ETag/If-Modified-Since caching, non-200 telemetry. `SEC_USER_AGENT`
  env sets the declared User-Agent.
- `src/core/delta_store.py` — SHA-256 dedupe via `data/state/seen_hashes.json`.
- `src/core/alce_packet.py` — strict ALCE delta schema (radar, source_type,
  entity_ticker, event_date, source_url, verbatim_excerpt, delta_hash,
  severity_hint, fetched_at_utc).
- `src/core/price_alerts.py` — IN BUY ZONE / NEAR ZONE (+5%) / Above Target
  evaluation; yfinance latest-close fetcher (lazy import).
- `src/feeds/sec_edgar.py` — shared EDGAR submissions watcher
  (8-K/10-Q/10-K/6-K/20-F) emitting ALCE packets.
- `tests/test_schema_guards.py` — CI hard gates: ALCE evidence fields,
  no email-sending code, no hardcoded secrets, buy-zone integrity.
- `tests/test_parsers.py` — offline fixture tests.

## Later phases (not in Phase 1)

Phase 2: AI Cyber + AI BioPharma JSON feeds. Phase 3: AI Energy + AI Infra
feeds. Phase 4: scheduled ingest workflows, shadow runs, cutover.

## Run

```bash
pip install -r requirements.txt pytest
python -m pytest tests/ -q
python -m src.build_briefs            # offline, NO DATA rows
python -m src.build_briefs --fetch-prices
```
