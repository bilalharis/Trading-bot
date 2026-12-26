<?php
require_once __DIR__ . '/config.php';
require_once __DIR__ . '/scan.php';

if (HB_KEY === 'CHANGE_ME_TO_A_LONG_RANDOM_WORD' || !hash_equals(HB_KEY, (string)($_GET['key'] ?? ''))) {
    http_response_code(403);
    exit('Forbidden. Set HB_KEY in config.php and open this page with ?key=YOUR_WORD');
}
@set_time_limit(180);
@ini_set('memory_limit', '256M');

$opt = ['min_volume' => $_GET['min_volume'] ?? 100000, 'include_open' => isset($_GET['include_open'])];
$r = hb_scan($opt);

if (isset($_GET['json'])) { header('Content-Type: application/json'); echo json_encode($r); exit; }

function f($v) { return rtrim(rtrim(number_format($v, 8, '.', ''), '0'), '.'); }
$key = htmlspecialchars($_GET['key']);
?>
<!doctype html>
<html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Hidden Bullish Scanner</title>
<style>
body{font-family:system-ui,sans-serif;background:#111;color:#ddd;margin:0;padding:12px}
h1{font-size:18px;margin:0 0 4px} .sub{color:#888;font-size:13px;margin-bottom:12px}
table{border-collapse:collapse;width:100%;font-size:14px} th,td{padding:6px 8px;text-align:right;border-bottom:1px solid #2a2a2a;white-space:nowrap}
th:first-child,td:first-child,th:nth-child(2),td:nth-child(2){text-align:left} th{color:#999;font-weight:600}
.wrap{overflow-x:auto} .forming{color:#4ade80} .late{color:#f59e0b} a{color:#60a5fa}
.err{color:#f87171}
</style></head><body>
<h1>Hidden bullish setups &middot; 1h &middot; RSI 30&ndash;40</h1>
<div class="sub"><?= $r['time'] ?> &middot; Binance first, then MEXC &middot; <a href="?key=<?= $key ?>">rescan</a>
 &middot; <a href="?key=<?= $key ?>&include_open=1">include forming candle</a></div>
<?php foreach ($r['errors'] as $e): ?><div class="err"><?= htmlspecialchars($e) ?></div><?php endforeach; ?>
<?php if (!$r['hits']): ?><p>No coin matches right now.</p><?php else: ?>
<div class="wrap"><table>
<tr><th>Exchange</th><th>Coin</th><th>Status</th><th>Price</th><th>1% target</th><th>Up from low</th><th>RSI A&rarr;B</th><th>Price A&rarr;B</th></tr>
<?php foreach ($r['hits'] as $h): ?>
<tr><td><?= $h['exchange'] ?></td><td><?= $h['coin'] ?></td>
<td class="<?= $h['bars_since_b'] == 0 ? 'forming' : '' ?>"><?= $h['bars_since_b'] == 0 ? 'FORMING' : 'CONFIRMED +' . $h['bars_since_b'] ?></td>
<td><?= f($h['price']) ?></td><td><?= f($h['target_1pct']) ?></td>
<td class="<?= $h['up_from_low'] >= 1 ? 'late' : '' ?>"><?= sprintf('%+.2f%%', $h['up_from_low']) ?></td>
<td><?= sprintf('%.1f &rarr; %.1f', $h['rsi_a'], $h['rsi_b']) ?></td>
<td><?= f($h['price_a']) ?> &rarr; <?= f($h['price_b']) ?></td></tr>
<?php endforeach; ?></table></div>
<p class="sub">Orange "Up from low" = already moved 1%+, probably too late for a 1% scalp. Always confirm on the chart.</p>
<?php endif; ?></body></html>
