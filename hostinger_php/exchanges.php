<?php
// Public market data for Binance and MEXC spot (no API key). Uses curl, fetching many pairs in parallel.

const HB_EXCHANGES = [
    'Binance' => ['hosts' => ['https://api.binance.com', 'https://data-api.binance.vision'], 'interval' => '1h'],
    'MEXC'    => ['hosts' => ['https://api.mexc.com'], 'interval' => '60m'],
];

function hb_get(string $name, string $path, array $q = []) {
    static $good = [];   // remember the host that works so blocked ones are not retried
    foreach (isset($good[$name]) ? [$good[$name]] : HB_EXCHANGES[$name]['hosts'] as $host) {
        $ch = curl_init($host . $path . ($q ? '?' . http_build_query($q) : ''));
        curl_setopt_array($ch, [CURLOPT_RETURNTRANSFER => true, CURLOPT_TIMEOUT => 20, CURLOPT_USERAGENT => 'hb-scanner']);
        $body = curl_exec($ch);
        $code = curl_getinfo($ch, CURLINFO_HTTP_CODE);
        curl_close($ch);
        if ($body !== false && $code == 200 && ($j = json_decode($body, true)) !== null) { $good[$name] = $host; return [$host, $j]; }
    }
    throw new RuntimeException("$name: $path failed");
}

function hb_symbols(string $name, string $quote, float $minVol): array {
    [, $info] = hb_get($name, '/api/v3/exchangeInfo');
    $ok = [];
    foreach ($info['symbols'] as $s) {
        $live = $name === 'MEXC' ? in_array((string)($s['status'] ?? ''), ['1', 'ENABLED'], true) : ($s['status'] ?? '') === 'TRADING';
        if ($live && $s['quoteAsset'] === $quote && ($s['isSpotTradingAllowed'] ?? true)) $ok[$s['symbol']] = true;
    }
    [, $tick] = hb_get($name, '/api/v3/ticker/24hr');
    $out = [];
    foreach ($tick as $t) {
        if (isset($ok[$t['symbol']]) && (float)($t['quoteVolume'] ?? 0) >= $minVol) $out[] = $t['symbol'];
    }
    sort($out);
    return $out;
}

// Returns [symbol => ['lows'=>[], 'closes'=>[]]] for the given symbols.
function hb_candles(string $name, array $symbols, int $limit, bool $includeOpen, int $parallel = 20): array {
    [$host] = hb_get($name, '/api/v3/ping');   // picks a reachable host
    $interval = HB_EXCHANGES[$name]['interval'];
    $result = [];
    foreach (array_chunk($symbols, $parallel) as $chunk) {
        $mh = curl_multi_init();
        $handles = [];
        foreach ($chunk as $sym) {
            $ch = curl_init($host . '/api/v3/klines?' . http_build_query(['symbol' => $sym, 'interval' => $interval, 'limit' => $limit + 1]));
            curl_setopt_array($ch, [CURLOPT_RETURNTRANSFER => true, CURLOPT_TIMEOUT => 20, CURLOPT_USERAGENT => 'hb-scanner']);
            curl_multi_add_handle($mh, $ch);
            $handles[$sym] = $ch;
        }
        do {
            $status = curl_multi_exec($mh, $running);
            if ($running) curl_multi_select($mh, 1.0);
        } while ($running && $status == CURLM_OK);
        foreach ($handles as $sym => $ch) {
            $rows = json_decode((string)curl_multi_getcontent($ch), true);
            curl_multi_remove_handle($mh, $ch);
            curl_close($ch);
            if (!is_array($rows) || !$rows || !isset($rows[0][3])) continue;
            if (!$includeOpen) array_pop($rows);
            $result[$sym] = ['lows' => array_map(fn($r) => (float)$r[3], $rows), 'closes' => array_map(fn($r) => (float)$r[4], $rows)];
        }
        curl_multi_close($mh);
    }
    return $result;
}
