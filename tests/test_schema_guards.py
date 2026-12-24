"""CI hard gates: ALCE schema, no email-sending code, no hardcoded secrets,
buy-zone config integrity. These tests must fail the build, not warn."""
import re
from pathlib import Path

import pytest
import yaml

from src.core.alce_packet import AlceSchemaError, build_packet, validate_packet

ROOT = Path(__file__).resolve().parent.parent

EXPECTED_ZONES = {
    "ai_infrastructure": {"TSM": 315.00, "ASML": 1180.00, "KLAC": 125.00,
                          "NVDA": 125.00, "AVGO": 335.00, "ANET": 185.00,
                          "VRT": 165.00, "MSFT": 415.00, "ETN": 305.00},
    "ai_energy_grid": {"GEV": 700.00, "ETN": 305.00, "HUBB": 405.00,
                       "PWR": 560.00, "VST": 132.00, "CEG": 245.00,
                       "TLN": 355.00, "CCJ": 58.00},
    "ai_cybersecurity": {"PANW": 410.00, "CRWD": 205.00, "NET": 315.00,
                         "OKTA": 185.00, "RBRK": 115.00, "DDOG": 170.00,
                         "FTNT": 160.00, "MSFT": 415.00},
    "ai_biopharma": {"GENB": 9.00, "IAM": 11.00, "TXG": 45.00, "TWST": 90.00,
                     "TEM": 48.00, "TMO": 620.00, "NVO": 36.50},
}


def _source_files():
    for base in (ROOT / "src", ROOT / "config", ROOT / ".github"):
        yield from (p for p in base.rglob("*") if p.is_file())


def test_no_email_sending_code():
    banned = [r"\bsmtplib\b", r"\bSMTP\b", r"sendmail", r":587\b", r":465\b",
              r"port\s*=\s*587", r"port\s*=\s*465"]
    for path in _source_files():
        text = path.read_text(encoding="utf-8", errors="ignore")
        for pattern in banned:
            assert not re.search(pattern, text), f"{pattern} found in {path}"


def test_no_hardcoded_secrets():
    patterns = [
        r"(?i)(api[_-]?key|secret|password|passwd|token)\s*=\s*['\"][^'\"]{8,}['\"]",
        r"AKIA[0-9A-Z]{16}",                      # AWS access key id
        r"ghp_[A-Za-z0-9]{36,}",                  # GitHub PAT
        r"github_pat_[A-Za-z0-9_]{20,}",
        r"-----BEGIN (RSA |EC )?PRIVATE KEY-----",
    ]
    for path in _source_files():
        text = path.read_text(encoding="utf-8", errors="ignore")
        for pattern in patterns:
            assert not re.search(pattern, text), f"secret-like {pattern} in {path}"


def test_watchlists_match_phase1_ticket():
    cfg = yaml.safe_load((ROOT / "config/watchlists.yaml").read_text())["radars"]
    assert set(cfg) == set(EXPECTED_ZONES)
    unique = set()
    for radar, zones in EXPECTED_ZONES.items():
        assert cfg[radar]["buy_zones"] == zones, radar
        unique.update(zones)
    assert len(unique) == 30  # 32 entries, ETN/MSFT shared across radars


def test_alce_packet_requires_evidence_fields():
    good = build_packet(radar="ai_cybersecurity", source_type="sec_edgar",
                        entity_ticker="PANW", event_date="2026-12-22",
                        source_url="https://www.sec.gov/example",
                        verbatim_excerpt="Form 8-K filed 2026-12-22")
    validate_packet(good)
    for field_name in ("source_url", "verbatim_excerpt", "fetched_at_utc"):
        bad = {**good, field_name: ""}
        with pytest.raises(AlceSchemaError):
            validate_packet(bad)
        bad = {k: v for k, v in good.items() if k != field_name}
        with pytest.raises(AlceSchemaError):
            validate_packet(bad)


def test_lbnl_haircut_guard():
    """Hard gate: ai_energy enforces haircut_mw = round(raw_mw * 0.13, 2)
    on every unexecuted queue record and never drops haircut_mw."""
    from src.feeds import ai_energy

    assert ai_energy.HAIRCUT == 0.13
    for raw in (0, 1, 333.33, 1000, 123456.78):
        assert ai_energy.apply_haircut(raw) == round(raw * 0.13, 2)
    record = ai_energy.queue_record("X", "Active", "Solar", 1000,
                                    firm=True)
    assert record["haircut_mw"] == 130.0
    aggregate = ai_energy.aggregate_queue([record])
    for field_name in ("raw_mw", "firm_backlog_mw", "soft_slot_mw",
                       "haircut_mw", "firm_haircut_mw",
                       "soft_haircut_mw"):
        assert field_name in aggregate, field_name
    # No other queue-MW multiplier may creep into ai_energy.py: the only
    # numeric literal multiplied against MW values is HAIRCUT itself.
    source = (ROOT / "src/feeds/ai_energy.py").read_text(encoding="utf-8")
    assert "raw_mw) * HAIRCUT" in source or "raw_mw * HAIRCUT" in source
    for match in re.finditer(r"\*\s*(0\.\d+)", source):
        assert match.group(1) == "0.13", (
            f"non-LBNL multiplier {match.group(1)} in ai_energy.py")
