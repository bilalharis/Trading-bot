# Trading-bot: Hidden Bullish RSI Scanner

Scans every USDT spot pair on **Binance** and **MEXC** (1h timeframe) and lists coins
where a *hidden bullish* is building inside the RSI 30–40 zone.

## Rules it checks
- RSI(14) on 1h closes (Wilder, same as TradingView).
- Two RSI lows, A (older) and B (newer), 4–20 candles apart, both between 30 and 40.
- RSI B is higher than RSI A (RSI points up) while the price wick low at B is lower than at A (price points down).
- RSI stays above the A→B line (drawn from below); B is within the last 3 candles.
- Trend does not matter.

## Run
```bash
pip install requests
python -m hidden_bullish.scanner                 # scan once
python -m hidden_bullish.scanner --watch 5       # rescan every 5 minutes
python -m hidden_bullish.scanner --exchanges mexc --include-open   # include the forming candle
```
Status `FORMING` = low B is the latest candle; `CONFIRMED +n` = n candles have passed since B.
Useful flags: `--min-volume`, `--zone-low/--zone-high`, `--max-age`.

Tests: `python -m unittest discover -s tests`

This is a screening tool, not financial advice. Always confirm the setup on the chart.

## Deploy on a Linux server (e.g. Hostinger VPS)
```bash
tar xzf hidden-bullish-scanner.tar.gz && cd Trading-bot
python3 -m venv venv && ./venv/bin/pip install -r requirements.txt
./venv/bin/python -m hidden_bullish.scanner                # one scan
./venv/bin/python -m hidden_bullish.scanner --watch 5      # rescan every 5 min (use inside tmux/screen)
```

## Hostinger shared hosting (Premium plan, no VPS): PHP version
Folder `hostinger_php/` is the same scanner in PHP. Upload it, set the key in `config.php`, open `index.php?key=YOUR_WORD`.
