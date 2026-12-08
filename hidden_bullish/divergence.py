"""RSI and divergence detection. Pure functions, no network access.

The setup this module looks for (the trader's "hidden bullish"):

* 1-hour candles, RSI(14) on close, Wilder smoothing (same as TradingView).
* Two RSI swing lows, A (older) and B (newer), a few candles apart.
* Both RSI lows sit inside the 30-40 zone.
* RSI low B is HIGHER than RSI low A  -> RSI line points up.
* Price low (wick) at B is LOWER than price low at A -> price line points down.
* Between A and B the RSI stays above the straight line from A to B
  (the line can be drawn "from below", touching only the two lows).
* B is recent (the setup is building now) and RSI has not gone below B since.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Settings:
    rsi_length: int = 14
    zone_low: float = 30.0          # bottom horizontal line on the RSI
    zone_high: float = 40.0         # top horizontal line on the RSI
    left_bars: int = 2              # a swing low must be the lowest of the N candles before it
    min_gap: int = 4                # min candles between the two lows
    max_gap: int = 20               # max candles between the two lows (~12 in your example)
    max_age: int = 3                # newest low must be within the last N closed candles
    min_rsi_rise: float = 0.5       # RSI low B must be at least this much above RSI low A
    min_bounce: float = 3.0         # RSI must rise this much above low A somewhere between A and B
    wick_window: int = 1            # price low = lowest wick within +-N candles of the RSI low


@dataclass
class Setup:
    a: int                  # index of older low
    b: int                  # index of newer low
    rsi_a: float
    rsi_b: float
    price_a: float
    price_b: float
    rsi_now: float
    bars_since_b: int

    @property
    def status(self) -> str:
        return "FORMING" if self.bars_since_b == 0 else f"CONFIRMED +{self.bars_since_b}"


def rsi(closes: list[float], length: int = 14) -> list[float | None]:
    """Wilder RSI, identical to TradingView's ta.rsi(close, 14)."""
    n = len(closes)
    out: list[float | None] = [None] * n
    if n <= length:
        return out
    gains = losses = 0.0
    for i in range(1, length + 1):
        ch = closes[i] - closes[i - 1]
        gains += max(ch, 0.0)
        losses += max(-ch, 0.0)
    avg_g, avg_l = gains / length, losses / length

    def value(g: float, l: float) -> float:
        if l == 0:
            return 100.0 if g > 0 else 50.0
        return 100.0 - 100.0 / (1.0 + g / l)

    out[length] = value(avg_g, avg_l)
    for i in range(length + 1, n):
        ch = closes[i] - closes[i - 1]
        avg_g = (avg_g * (length - 1) + max(ch, 0.0)) / length
        avg_l = (avg_l * (length - 1) + max(-ch, 0.0)) / length
        out[i] = value(avg_g, avg_l)
    return out


def _in_zone(v: float, s: Settings) -> bool:
    return s.zone_low <= v <= s.zone_high


def _is_swing_low(r: list[float | None], i: int, left: int, right_end: int) -> bool:
    """r[i] is <= the `left` values before it and <= every value after it up to right_end."""
    if i - left < 0 or r[i] is None:
        return False
    window = r[i - left:i] + r[i + 1:right_end + 1]
    return all(v is not None and r[i] <= v for v in window)


def _price_low(lows: list[float], i: int, w: int, last: int) -> float:
    return min(lows[max(0, i - w):min(last, i + w) + 1])


def find_setup(lows: list[float], closes: list[float], s: Settings | None = None,
               end: int | None = None) -> Setup | None:
    """Look for a building setup as of candle index `end` (default: last candle).

    Only candles 0..end are used, so this can also be run on history bar by bar.
    """
    s = s or Settings()
    last = len(closes) - 1 if end is None else end
    r = rsi(closes[:last + 1], s.rsi_length)

    # Newest low B: recent, in the zone, lowest of the left window and nothing lower since.
    for b in range(last, max(last - s.max_age, 0) - 1, -1):
        if r[b] is None or not _in_zone(r[b], s):
            continue
        if not _is_swing_low(r, b, s.left_bars, last):
            continue
        price_b = _price_low(lows, b, s.wick_window, last)

        # Older low A must be the NEAREST previous RSI swing low (the one you would connect to).
        # If that one fails any rule, this B is not a hidden bullish -- do not skip back to an older low.
        for a in range(b - s.min_gap, max(b - s.max_gap, 0) - 1, -1):
            if r[a] is None or not _is_swing_low(r, a, s.left_bars, min(a + s.left_bars, b)):
                continue
            if not _in_zone(r[a], s) or r[b] - r[a] < s.min_rsi_rise:
                break
            between = r[a + 1:b]
            if any(v is None for v in between):
                break
            # RSI must bounce between the lows and stay above the line A->B.
            if max(between) - r[a] < s.min_bounce:
                break
            slope = (r[b] - r[a]) / (b - a)
            if any(v < r[a] + slope * (k + 1) - 1e-9 for k, v in enumerate(between)):
                break
            price_a = _price_low(lows, a, s.wick_window, last)
            if price_b >= price_a:
                break
            return Setup(a=a, b=b, rsi_a=r[a], rsi_b=r[b], price_a=price_a,
                         price_b=price_b, rsi_now=r[last], bars_since_b=last - b)
    return None
