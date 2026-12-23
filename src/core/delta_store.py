"""SHA-256 delta deduplication backed by data/state/seen_hashes.json."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path


def content_hash(*parts: str) -> str:
    h = hashlib.sha256()
    for part in parts:
        h.update(part.encode("utf-8"))
        h.update(b"\x00")
    return h.hexdigest()


class DeltaStore:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self._seen: set[str] = set()
        if self.path.exists():
            data = json.loads(self.path.read_text(encoding="utf-8"))
            self._seen = set(data.get("seen", []))

    def is_new(self, delta_hash: str) -> bool:
        return delta_hash not in self._seen

    def filter_new(self, packets: list[dict]) -> list[dict]:
        """Return only packets whose delta_hash has never been emitted."""
        return [p for p in packets if self.is_new(p["delta_hash"])]

    def mark_seen(self, delta_hashes) -> None:
        self._seen.update(delta_hashes)

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"seen": sorted(self._seen)}
        tmp = self.path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        tmp.replace(self.path)

    def __len__(self) -> int:
        return len(self._seen)
