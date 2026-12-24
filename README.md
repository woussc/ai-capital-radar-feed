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

## Phase 3 (AI Energy + AI Infra feeds)

- `src/feeds/ai_energy.py` — FERC eLibrary docket watch (RM26-4,
  EL25-49, EL27-21, family-wide; Issuance = `ferc_issuance_p0_candidate`,
  Submittal = medium; successor dockets EL26-67..72 / ER27-5xx noted,
  not tracked), EIA-860M monthly release index (xlsx download attempted;
  EIA bot wall lands as explicit DEGRADED health, `EIA_API_KEY` optional),
  NRC advanced-reactor vendor pages (NuScale/SMR, Oklo, TerraPower,
  Kairos, X-energy; content-hash + status lines), PJM cycle queue XML
  (TC1/TC2/C01 export; serial queue not included) and ERCOT GIS workbook
  (MIS report 15933) via openpyxl — hand-rolled, no gridstatus/pandas.
- **Hard LBNL 13% haircut**: `haircut_mw = round(raw_mw * 0.13, 2)`
  through the single `apply_haircut()` choke point, guarded in
  `tests/test_schema_guards.py`. Provenance: LBNL Queued Up — 13% of
  capacity requesting interconnection in 2000-2020 reached operation by
  end-2025; a historical cohort completion rate applied as a deliberate
  conservative convention to active/unexecuted MW only (withdrawn and
  operational excluded). Firm = IA executed (ERCOT IA Signed; PJM Final
  Agreement stage), soft = pre-IA; haircut applied to firm, soft, total.
  Queue packets are aggregate per ISO per run; per-project state is kept
  compactly in `state.json`.
- `src/feeds/ai_infra.py` — TSMC monthly revenue via SEC 6-K
  (`tsmc_monthly_revenue_p0_candidate`; investor.tsmc.com bot-walled,
  attempted and health-logged), Taiwan MOF HS-section exports (section
  16 machinery & electrical contains HS 8471/8542 — section-level proxy,
  never labelled HS4; chapter endpoint unverified), GPU cloud price
  medians H100/H200/B200/GB200 (hundredthrun/gpu-cloud-prices,
  single-maintainer source), EDGAR submissions + XBRL companyconcept
  deltas (capex / operating lease liability / remaining performance
  obligation) for infra tickers with CIKs; IFX/2454.TW/005930.KS marked
  no-EDGAR in `config/entity_map.yaml`. SPV/debt and D&A useful-life
  filing-text scan is a noted gap.
- Baseline semantics: first run establishes state, no deltas except
  FERC Issuance filed in the last 30 days and the latest TSMC revenue
  month (P0 backfills). Outputs under `data/ai_energy/` and
  `data/ai_infra/`.
- SEC EDGAR fair access requires an email-shaped contact in the
  User-Agent (repo-URL form returns HTTP 403, verified 2026-12-24).
  Set `SEC_USER_AGENT="<project> <contact email>"` in the environment /
  Phase 4 Actions variables; no contact address is committed.

## Phase 4 (scheduled ingest + Sunday rollup)

- `.github/workflows/weekday_ingest.yml` — Mon-Fri 07:30 & 20:30 SGT
  (cron `30 23 * * 0-4` and `30 12 * * 1-5` UTC) + `workflow_dispatch`
  with optional `radar` filter
  (`all|ai_infra|ai_energy|ai_cyber|ai_biopharma`). Runs all 4 feed
  modules in normal mode (seen-hash dedupe exercised) plus
  `build_briefs.py --fetch-prices` (buy-zone price alerts).
- `.github/workflows/sunday_rollup.yml` — Sun 20:30 SGT
  (cron `30 12 * * 0` UTC) + `workflow_dispatch`. Runs `src/rollup.py`:
  7-day deltas from each radar's `deltas.jsonl`, IN BUY ZONE / NEAR
  ZONE proximity across the 30 priority tickers, and latest-snapshot
  feed health (DEGRADED / 429 counts) into
  `data/sunday_redteam/weekly_digest.md` + `weekly_snapshot.json`.
  Price-fetch failure is a health note with NO DATA rows, never a
  guessed price.
- Both workflows: `permissions: contents: write`, concurrency group
  `radar-ingest` (queue, never cancel in progress),
  `timeout-minutes: 30`, bot identity `github-actions[bot]`.
  Schedules go live as soon as the workflow files land on `main`.
- Semantic-diff commit gating (`src/semantic_diff.py`): every run
  rewrites timestamps/telemetry, so workflows commit `data/` with
  `[skip ci]` only when packets, health, or prior state changed after
  stripping volatile fields (`generated_at_utc`, `fetched_at_utc`,
  `updated_at_utc`, `http_telemetry`).
- Health gate: after the state commit, `weekday_ingest` runs
  `python -m src.semantic_diff --health-gate`, which fails the run
  (red) if any feed failed beyond the documented expected fallbacks —
  `eia_860m` DEGRADED (xlsx bot wall, index-only) and `biorxiv`
  partial category failure (some categories scanned OK). State is
  committed first so a red run never loses it.
- Secret: `SEC_USER_AGENT` (Actions secret, email-shaped contact
  required by SEC fair access; value never committed). `EIA_API_KEY`
  is not provisioned — no code reads it; EIA-860M falls back to
  release-index detection with DEGRADED health.
- Pre-baseline: SEC 8-K Item 1.05 and bioRxiv state were completed
  locally in normal mode before shadow runs, so shadow Run #1 does
  not burst baseline-completion packets.
- Shadow protocol: dispatch `weekday_ingest` twice and
  `sunday_rollup` once; verify all 4 `latest_snapshot.json` +
  `weekly_digest.md` on `main`, `feeds_failed` only documented
  fallbacks, zero duplicate delta hashes on Run #2, and all 30 buy
  zones evaluating. Then route to Gemini; cutover of the Gemini
  scheduled radars to GitHub-first is the Gemini audit + SHUAI
  approval gate, not automatic on shadow success.
- Zero email-sending code; zero LLM calls in Actions.

## Run

```bash
pip install -r requirements.txt pytest
python -m pytest tests/ -q
python -m src.build_briefs            # offline, NO DATA rows
python -m src.build_briefs --fetch-prices
python -m src.run_feeds --radar all --dry-run   # live fetch, writes snapshots
python -m src.run_feeds --radar all             # normal: marks seen hashes
python -m src.rollup                            # Sunday weekly digest
python -m src.semantic_diff --health-gate       # unexpected feed failures?
```
