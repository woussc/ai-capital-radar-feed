"""ALCE delta packet: strict schema enforced on every emitted delta."""
from __future__ import annotations

from datetime import datetime, timezone

from src.core.delta_store import content_hash

REQUIRED_FIELDS = (
    "radar", "source_type", "entity_ticker", "event_date", "source_url",
    "verbatim_excerpt", "delta_hash", "severity_hint", "fetched_at_utc",
)
SEVERITY_HINTS = ("low", "medium", "high")


class AlceSchemaError(ValueError):
    pass


def build_packet(*, radar: str, source_type: str, entity_ticker: str,
                 event_date: str, source_url: str, verbatim_excerpt: str,
                 severity_hint: str = "medium",
                 fetched_at_utc: str | None = None) -> dict:
    packet = {
        "radar": radar,
        "source_type": source_type,
        "entity_ticker": entity_ticker,
        "event_date": event_date,
        "source_url": source_url,
        "verbatim_excerpt": verbatim_excerpt,
        "delta_hash": content_hash(radar, source_type, entity_ticker,
                                   event_date, source_url, verbatim_excerpt),
        "severity_hint": severity_hint,
        "fetched_at_utc": fetched_at_utc or datetime.now(timezone.utc).isoformat(),
    }
    validate_packet(packet)
    return packet


def validate_packet(packet: dict) -> None:
    for field_name in REQUIRED_FIELDS:
        value = packet.get(field_name)
        if value is None or (isinstance(value, str) and not value.strip()):
            raise AlceSchemaError(f"ALCE packet missing/empty field: {field_name}")
    if packet["severity_hint"] not in SEVERITY_HINTS:
        raise AlceSchemaError(f"bad severity_hint: {packet['severity_hint']!r}")
    if not str(packet["source_url"]).startswith(("http://", "https://")):
        raise AlceSchemaError(f"source_url not a URL: {packet['source_url']!r}")
    # fetched_at_utc must parse as ISO-8601
    datetime.fromisoformat(str(packet["fetched_at_utc"]).replace("Z", "+00:00"))
