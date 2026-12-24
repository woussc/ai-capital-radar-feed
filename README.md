# AI Capital Radar Feeds

Deterministic Tier 1 feed ingestion for four AI Capital Radars:
AI Infrastructure, AI Energy & Grid, AI & Cybersecurity, AI BioPharma.

Standalone public repo. Snapshots commit to `main` for review — no email
sending anywhere, no secrets committed. Macro/central-bank work stays in
`woussc/Loopagent` (Module 05); nothing from that repo lives here.

## Phase 1 (this scaffold)

- `config/watchlists.yaml` — tracked tickers + 30 unique Target Buy Zone
  levels across the 4 radars (32 entries; ETN/MSFT shared).
  **Sync status: verified 2026-12-24** — Gemini audit cross-checked all
  30 unique levels against the 4 live Google Sheets, 100% match.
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

## Phase 2 (AI Cyber + AI BioPharma feeds)

- `config/entity_map.yaml` — auditable ticker -> source-name mapping
  (KEV vendorProject, FedRAMP provider, ClinicalTrials lead sponsor,
  openFDA sponsor). Exact/normalized matching only, no fuzzy guessing.
  Universe closed as named in the Phase 2 ticket; ROCHE is name-only.
- `src/feeds/ai_cyber.py` — CISA KEV diff (P0), SEC 8-K Item 1.05 filter
  (P0, hand-rolled on `sec_edgar.py` parsing), MITRE ATT&CK STIX
  release-tag change, FedRAMP provider authorization-status diff
  (official GSA marketplace data.json). P0/TIER4 tagging is encoded in
  `source_type`; the strict 9-field ALCE schema is unchanged.
- `src/feeds/ai_biopharma.py` — ClinicalTrials.gov v2 status / phase /
  primary-completion-slip (>30 days) diff, openFDA Drugs@FDA approvals +
  enforcement safety actions, bioRxiv/PubMed literature capture
  (`*_tier4_*`, never P0).
- `src/run_feeds.py` — runner with per-feed failure isolation into the
  health block (`feeds_ok`, `feeds_failed`, `http_429_count`); a failed
  feed is reported with its error and its prior state preserved, never
  silently dropped. Outputs per radar under `data/ai_cyber/` and
  `data/ai_biopharma/`: `latest_snapshot.json`, `deltas.jsonl`,
  `latest_digest.md`, `state.json`.
- Baseline semantics: the first run establishes prior state
  (`state.json`) and emits no deltas, except CISA KEV tracked-vendor
  entries added in the last 30 days, which are emitted as a backfill.
  Deltas flow from run 2. The 23 secondary AI BioPharma buy zones in the
  Sheet are intentionally not included; the 7 priority zones are intact.

## Later phases

Phase 3: AI Energy + AI Infra feeds. Phase 4: scheduled ingest
workflows, shadow runs, cutover.

## Run

```bash
pip install -r requirements.txt pytest
python -m pytest tests/ -q
python -m src.build_briefs            # offline, NO DATA rows
python -m src.build_briefs --fetch-prices
python -m src.run_feeds --radar all --dry-run   # live fetch, writes snapshots
```
