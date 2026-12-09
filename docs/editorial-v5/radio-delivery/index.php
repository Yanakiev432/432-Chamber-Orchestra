<?php
declare(strict_types=1);
// Only the PHP endpoint is web accessible. Assets and grants are outside document root.
ini_set('display_errors', '0');
const ROOT = '/home/hzorche/432-radio-private-v5-20261209';
const BASE = '/radio-delivery/';
const COOKIE = '__Secure-432radio';
header('Cache-Control: private, no-store, max-age=0');
header('Referrer-Policy: no-referrer');
header('X-Robots-Tag: noindex, nofollow, noarchive');
header('X-Content-Type-Options: nosniff');
header('X-Frame-Options: DENY');
header("Content-Security-Policy: default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'");
function deny(int $status=403): void {
    http_response_code($status);
    header('Content-Type: text/plain; charset=UTF-8');
    echo "Access unavailable.\n";
    exit;
}
if (($_SERVER['HTTP_HOST'] ?? '') !== '432hz-orchestra.com' ||
    !in_array(strtolower($_SERVER['HTTPS'] ?? ''), ['on','1'], true)) deny(404);
function load_json(string $path): ?array {
    if (!is_file($path)) return null;
    $raw = @file_get_contents($path);
    if ($raw === false) return null;
    $data = json_decode($raw, true);
    return is_array($data) ? $data : null;
}
function grant($token): ?array {
    if (!is_string($token) || !preg_match('/\A[a-f0-9]{64}\z/D', $token)) return null;
    $g = load_json(ROOT.'/grants/'.hash('sha256',$token).'.json');
    if (!$g || !isset($g['expires'], $g['releases']) || !is_int($g['expires']) ||
        $g['expires'] <= time() || !is_array($g['releases'])) return null;
    return $g;
}
function h(string $s): string {return htmlspecialchars($s, ENT_QUOTES|ENT_SUBSTITUTE, 'UTF-8');}
$method = $_SERVER['REQUEST_METHOD'] ?? '';
if (!in_array($method, ['GET','HEAD','POST'], true)) deny(405);
if ($method === 'POST') {
    if ($_GET || count($_POST) !== 1 || !isset($_POST['code'])) deny(400);
    $token = $_POST['code'];
    $g = grant($token);
    if (!$g) deny();
    setcookie(COOKIE, $token, ['expires'=>$g['expires'], 'path'=>BASE, 'secure'=>true, 'httponly'=>true, 'samesite'=>'Strict']);
    header('Location: '.BASE, true, 303);
    exit;
}
$g = grant($_COOKIE[COOKIE] ?? null);
if (isset($_GET['release'])) {
    if (count($_GET) !== 1 || !$g || !is_string($_GET['release']) ||
        !preg_match('/\A(?:0[1-9]|10)\z/D', $_GET['release'])) deny();
    $id = $_GET['release'];
    if (!in_array($id, $g['releases'], true)) deny();
    $m = load_json(ROOT.'/manifest.json');
    $f = $m[$id] ?? null;
    if (!is_array($f) || !isset($f['file'],$f['bytes']) || !is_string($f['file']) ||
        !preg_match('/\A[0-9]{2}_[A-Za-z0-9_]+_WAV_48k24_V5\.zip\z/D',$f['file'])) deny(503);
    $path = realpath(ROOT.'/packages/'.$f['file']);
    if (!$path || dirname($path) !== ROOT.'/packages' || !is_file($path)) deny(503);
    $size = filesize($path);
    if ($size === false || $size !== $f['bytes']) deny(503);
    $handle = @fopen($path, 'rb');
    if (!$handle) deny(503);
    $start = 0; $end = $size - 1;
    $range = $_SERVER['HTTP_RANGE'] ?? '';
    if ($range !== '') {
        if (!preg_match('/\Abytes=(\d{0,16})-(\d{0,16})\z/D',$range,$v) ||
            ($v[1] === '' && $v[2] === '')) {
            fclose($handle); header("Content-Range: bytes */$size"); deny(416);
        }
        if ($v[1] === '') {
            $suffix = (int)$v[2];
            if ($suffix <= 0) {fclose($handle);header("Content-Range: bytes */$size");deny(416);}
            $start = max(0,$size-$suffix);
        } else {
            $start = (int)$v[1];
            if ($v[2] !== '') $end = min($end,(int)$v[2]);
        }
        if ($start >= $size || $start > $end) {fclose($handle);header("Content-Range: bytes */$size");deny(416);}
        http_response_code(206);
        header("Content-Range: bytes $start-$end/$size");
    }
    $length = $end-$start+1;
    if (fseek($handle,$start) !== 0) {fclose($handle);deny(503);}
    header('Content-Type: application/zip');
    header('Content-Disposition: attachment; filename="'.$f['file'].'"');
    header('Accept-Ranges: bytes');
    header('Content-Length: '.$length);
    if ($method === 'HEAD') {fclose($handle);exit;}
    while (ob_get_level() > 0) ob_end_clean();
    @set_time_limit(0);
    $left = $length;
    while ($left > 0 && !feof($handle) && !connection_aborted()) {
        $chunk = fread($handle, min(1048576,$left));
        if ($chunk === false || $chunk === '') break;
        $left -= strlen($chunk); echo $chunk; flush();
    }
    fclose($handle); exit;
}
if ($_GET) deny(400);
header('Content-Type: text/html; charset=UTF-8');
if ($method === 'HEAD') exit;
?><!doctype html>
<html lang="en-GB"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>432 Chamber Orchestra | Private editorial delivery</title>
<style>body{background:#0d251f;color:#f0e8d9;font:17px/1.6 Georgia,serif;margin:0}main{max-width:760px;margin:60px auto;padding:24px}h1{font-weight:400}a{color:#e0c58f}label,input,button{display:block}input,button{font:inherit;padding:12px;margin:12px 0;max-width:100%;box-sizing:border-box}input{width:100%}button{background:#c7a76d;border:0;color:#122b22}li{margin:12px 0}.note{border-top:1px solid #c7a76d;padding-top:20px}</style>
<main><p>432 CHAMBER ORCHESTRA · A = 432 Hz</p><h1>Private editorial delivery</h1>
<?php if (!$g): ?>
<p>Use your individual access link or enter the access code supplied by the orchestra.</p>
<form method="post" action="/radio-delivery/" id="access"><label for="code">Access code</label><input id="code" name="code" type="password" maxlength="64" required autocomplete="off"><button type="submit">Open catalogue</button></form>
<script>const code=location.hash.slice(1);if(/^[a-f0-9]{64}$/.test(code)){history.replaceState(null,"",location.pathname);document.getElementById("code").value=code;document.getElementById("access").submit();}</script>
<?php else: $m = load_json(ROOT.'/manifest.json'); if (!$m) deny(503); ?>
<p>PCM WAV · stereo · 48 kHz · 24 bit. Each ZIP contains credits, track list and artwork.</p>
<ul><?php foreach ($g['releases'] as $id): if (!isset($m[$id])) continue; $f=$m[$id]; ?>
<li><a href="?release=<?=h($id)?>"><?=h($f['title'])?></a> — <?=h(number_format($f['bytes']/1048576,1))?> MiB</li>
<?php endforeach; ?></ul><p>Access expires <?=h(gmdate('j F Y, H:i', $g['expires']))?> UTC.</p>
<?php endif; ?>
<p class="note">For editorial evaluation only. No broadcast licence or redistribution permission is granted by access to this material. Please contact <a href="mailto:432orchestra@gmail.com">432orchestra@gmail.com</a> to discuss broadcast terms.</p></main></html>
