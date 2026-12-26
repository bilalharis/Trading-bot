<?php
// Port of hidden_bullish/divergence.py (same rules, same numbers).

function hb_settings(array $o = []): array {
    return $o + [
        'rsi_length' => 14, 'zone_low' => 30.0, 'zone_high' => 40.0,
        'left_bars' => 2, 'min_gap' => 4, 'max_gap' => 20, 'max_age' => 3,
        'min_rsi_rise' => 0.5, 'min_bounce' => 3.0, 'wick_window' => 1,
    ];
}

function hb_rsi(array $closes, int $length = 14): array {
    $n = count($closes);
    $out = array_fill(0, $n, null);
    if ($n <= $length) return $out;
    $g = $l = 0.0;
    for ($i = 1; $i <= $length; $i++) {
        $ch = $closes[$i] - $closes[$i - 1];
        $g += max($ch, 0.0);
        $l += max(-$ch, 0.0);
    }
    $ag = $g / $length; $al = $l / $length;
    $val = function ($g, $l) { return $l == 0 ? ($g > 0 ? 100.0 : 50.0) : 100.0 - 100.0 / (1.0 + $g / $l); };
    $out[$length] = $val($ag, $al);
    for ($i = $length + 1; $i < $n; $i++) {
        $ch = $closes[$i] - $closes[$i - 1];
        $ag = ($ag * ($length - 1) + max($ch, 0.0)) / $length;
        $al = ($al * ($length - 1) + max(-$ch, 0.0)) / $length;
        $out[$i] = $val($ag, $al);
    }
    return $out;
}

function hb_in_zone(float $v, array $s): bool { return $v >= $s['zone_low'] && $v <= $s['zone_high']; }

function hb_is_swing_low(array $r, int $i, int $left, int $rightEnd): bool {
    if ($i - $left < 0 || $r[$i] === null) return false;
    $idx = array_merge(range($i - $left, $i - 1), $i + 1 <= $rightEnd ? range($i + 1, $rightEnd) : []);
    foreach ($idx as $k) {
        if ($r[$k] === null || $r[$i] > $r[$k]) return false;
    }
    return true;
}

function hb_price_low(array $lows, int $i, int $w, int $last): float {
    return min(array_slice($lows, max(0, $i - $w), min($last, $i + $w) - max(0, $i - $w) + 1));
}

// Returns null or ['rsi_a','rsi_b','price_a','price_b','rsi_now','bars_since_b'].
function hb_find_setup(array $lows, array $closes, array $s): ?array {
    $last = count($closes) - 1;
    if ($last < 0) return null;
    $r = hb_rsi($closes, $s['rsi_length']);
    for ($b = $last; $b >= max($last - $s['max_age'], 0); $b--) {
        if ($r[$b] === null || !hb_in_zone($r[$b], $s)) continue;
        if (!hb_is_swing_low($r, $b, $s['left_bars'], $last)) continue;
        $priceB = hb_price_low($lows, $b, $s['wick_window'], $last);
        for ($a = $b - $s['min_gap']; $a >= max($b - $s['max_gap'], 0); $a--) {
            if ($r[$a] === null || !hb_is_swing_low($r, $a, $s['left_bars'], min($a + $s['left_bars'], $b))) continue;
            if (!hb_in_zone($r[$a], $s) || $r[$b] - $r[$a] < $s['min_rsi_rise']) break;
            $between = array_slice($r, $a + 1, $b - $a - 1);
            if (in_array(null, $between, true)) break;
            if (max($between) - $r[$a] < $s['min_bounce']) break;
            $slope = ($r[$b] - $r[$a]) / ($b - $a);
            $bad = false;
            foreach ($between as $k => $v) {
                if ($v < $r[$a] + $slope * ($k + 1) - 1e-9) { $bad = true; break; }
            }
            if ($bad) break;
            $priceA = hb_price_low($lows, $a, $s['wick_window'], $last);
            if ($priceB >= $priceA) break;
            return ['rsi_a' => $r[$a], 'rsi_b' => $r[$b], 'price_a' => $priceA, 'price_b' => $priceB,
                    'rsi_now' => $r[$last], 'bars_since_b' => $last - $b];
        }
    }
    return null;
}
