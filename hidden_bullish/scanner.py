"""Command line scanner: python -m hidden_bullish.scanner"""
from __future__ import annotations

import argparse
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone

from .divergence import Settings, find_setup
from .exchanges import ALL


def scan_exchange(ex, quote: str, min_vol: float, limit: int, include_open: bool,
                  settings: Settings, workers: int, log=print) -> list[tuple]:
    syms = ex.symbols(quote, min_vol)
    log(f"[{ex.name}] scanning {len(syms)} {quote} pairs on 1h ...")
    hits, failed = [], 0

    def work(sym):
        lows, closes = ex.candles(sym, limit, include_open)
        return sym, closes[-1] if closes else None, find_setup(lows, closes, settings)

    with ThreadPoolExecutor(max_workers=workers) as pool:
        futs = [pool.submit(work, s) for s in syms]
        for f in as_completed(futs):
            try:
                sym, price, setup = f.result()
            except Exception:
                failed += 1
                continue
            if setup:
                hits.append((ex.name, sym, price, setup))
    if failed:
        log(f"[{ex.name}] {failed} pairs could not be fetched")
    return hits


def run_once(args) -> list[tuple]:
    settings = Settings(zone_low=args.zone_low, zone_high=args.zone_high, max_age=args.max_age)
    hits = []
    for name in args.exchanges:
        try:
            hits += scan_exchange(ALL[name](), args.quote, args.min_volume, args.candles,
                                  args.include_open, settings, args.workers)
        except Exception as e:  # one exchange being down must not stop the other
            print(f"[{name}] skipped: {e}")
    order = {n.title() if n != 'mexc' else 'MEXC': i for i, n in enumerate(['binance', 'mexc'])}
    hits.sort(key=lambda h: (order.get(h[0], 9), h[3].bars_since_b, -(h[3].rsi_b - h[3].rsi_a)))
    return hits


def print_hits(hits: list[tuple]) -> None:
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    print(f"\n=== Hidden bullish setups (1h, RSI {30}-{40} zone) @ {now} ===")
    if not hits:
        print("No coin matches right now.")
        return
    print(f"{'Exchange':<8} {'Coin':<14} {'Price':>12} {'Status':<12} {'RSI low A':>9} {'RSI low B':>9} "
          f"{'Price A':>12} {'Price B':>12} {'RSI now':>8} {'Up from low':>11}")
    for ex, sym, price, s in hits:
        print(f"{ex:<8} {sym:<14} {price:>12.8g} {s.status:<12} {s.rsi_a:>9.1f} {s.rsi_b:>9.1f} "
              f"{s.price_a:>12.8g} {s.price_b:>12.8g} {s.rsi_now:>8.1f} {(price / s.price_b - 1) * 100:>+10.2f}%")
    print("'Up from low' = how far price is above the newest low; small values leave room for a 1% scalp.")
    print("Price B < Price A (market down) while RSI B > RSI A (RSI up) = hidden bullish. "
          "Always confirm on the chart before trading.")


def main() -> None:
    p = argparse.ArgumentParser(description="Scan Binance/MEXC spot for 1h hidden bullish RSI setups (30-40 zone).")
    p.add_argument("--exchanges", nargs="+", choices=list(ALL), default=list(ALL))
    p.add_argument("--quote", default="USDT")
    p.add_argument("--min-volume", type=float, default=100_000, help="min 24h quote volume (default 100000 USDT)")
    p.add_argument("--zone-low", type=float, default=30.0)
    p.add_argument("--zone-high", type=float, default=40.0)
    p.add_argument("--max-age", type=int, default=3, help="newest RSI low must be within the last N candles")
    p.add_argument("--candles", type=int, default=200)
    p.add_argument("--include-open", action="store_true", help="also use the still-forming candle (more real-time, may repaint)")
    p.add_argument("--workers", type=int, default=8)
    p.add_argument("--watch", type=int, metavar="MINUTES", help="repeat the scan every N minutes")
    args = p.parse_args()

    while True:
        print_hits(run_once(args))
        if not args.watch:
            break
        time.sleep(args.watch * 60)


if __name__ == "__main__":
    main()
