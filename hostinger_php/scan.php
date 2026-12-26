<?php
// Scan logic shared by the web page and the command line.
require_once __DIR__ . '/divergence.php';
require_once __DIR__ . '/exchanges.php';

function hb_scan(array $opt = []): array {
    $s = hb_settings();
    $quote = $opt['quote'] ?? 'USDT';
    $minVol = (float)($opt['min_volume'] ?? 100000);
    $includeOpen = (bool)($opt['include_open'] ?? false);
    $hits = []; $errors = [];
    foreach (['Binance', 'MEXC'] as $name) {          // Binance first, then MEXC
        try {
            $candles = hb_candles($name, hb_symbols($name, $quote, $minVol), 200, $includeOpen);
        } catch (Throwable $e) { $errors[] = $e->getMessage(); continue; }
        $found = [];
        foreach ($candles as $sym => $c) {
            $setup = hb_find_setup($c['lows'], $c['closes'], $s);
            if ($setup) {
                $price = end($c['closes']);
                $found[] = ['exchange' => $name, 'coin' => $sym, 'price' => $price,
                            'up_from_low' => ($price / $setup['price_b'] - 1) * 100,
                            'target_1pct' => $price * 1.01] + $setup;
            }
        }
        usort($found, fn($x, $y) => [$x['bars_since_b'], -($x['rsi_b'] - $x['rsi_a'])] <=> [$y['bars_since_b'], -($y['rsi_b'] - $y['rsi_a'])]);
        $hits = array_merge($hits, $found);
    }
    return ['hits' => $hits, 'errors' => $errors, 'time' => gmdate('Y-m-d H:i') . ' UTC'];
}

if (PHP_SAPI === 'cli' && realpath($argv[0] ?? '') === __FILE__) {
    $r = hb_scan(['include_open' => in_array('--include-open', $argv)]);
    foreach ($r['errors'] as $e) echo "error: $e\n";
    printf("%-8s %-14s %-12s %-12s %6s %6s %9s\n", 'Exch', 'Coin', 'Status', 'Price', 'RSI A', 'RSI B', 'UpFromLow');
    foreach ($r['hits'] as $h) {
        printf("%-8s %-14s %-12s %-12.8g %6.1f %6.1f %8.2f%%\n", $h['exchange'], $h['coin'],
            $h['bars_since_b'] == 0 ? 'FORMING' : 'CONFIRMED +' . $h['bars_since_b'], $h['price'], $h['rsi_a'], $h['rsi_b'], $h['up_from_low']);
    }
}
