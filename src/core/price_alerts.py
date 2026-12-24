"""Target Buy Zone evaluation. Pure logic + lazy yfinance close fetcher."""
from __future__ import annotations

import math

IN_ZONE = "IN BUY ZONE"
NEAR_ZONE = "NEAR ZONE"
ABOVE = "Above Target"
NEAR_BAND = 0.05  # <= +5% above target


def evaluate(close: float, target: float) -> dict:
    if target <= 0:
        raise ValueError("target must be positive")
    if close is None or not math.isfinite(close):
        raise ValueError("close must be finite")
    distance_pct = (close - target) / target * 100.0
    if close <= target:
        status = IN_ZONE
    elif close <= target * (1 + NEAR_BAND):
        status = NEAR_ZONE
    else:
        status = ABOVE
    return {"close": close, "target": target, "status": status,
            "distance_pct": round(distance_pct, 2)}


def evaluate_watchlist(buy_zones: dict, closes: dict) -> list[dict]:
    """closes: ticker -> latest close or None. Missing closes are reported,
    never guessed."""
    rows = []
    for ticker in sorted(buy_zones):
        close = closes.get(ticker)
        if close is None or not math.isfinite(close):
            rows.append({"ticker": ticker, "target": buy_zones[ticker],
                         "close": None, "status": "NO DATA",
                         "distance_pct": None})
        else:
            rows.append({"ticker": ticker, **evaluate(close, buy_zones[ticker])})
    return rows


def fetch_latest_closes(tickers: list[str]) -> dict:
    """Latest close per ticker via yfinance. Imported lazily so offline
    tests and CI schema guards never need the dependency or network."""
    import yfinance as yf

    closes: dict[str, float | None] = {}
    for ticker in tickers:
        try:
            hist = yf.Ticker(ticker).history(period="5d")
            # yfinance can return NaN closes (holiday/incomplete bars,
            # verified 2026-12-24); take the last finite close only.
            valid = [float(v) for v in hist["Close"]
                     if v is not None and math.isfinite(float(v))]
            closes[ticker] = valid[-1] if valid else None
        except Exception:
            closes[ticker] = None
    return closes
