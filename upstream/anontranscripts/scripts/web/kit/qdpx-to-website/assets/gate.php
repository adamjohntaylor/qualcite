<?php
declare(strict_types=1);

// ---- Configuration (substituted by build_site.py) -----------------------
const REWRITE_BASE  = '__REWRITE_BASE__';
const SESSION_HOURS = __SESSION_HOURS__;
const TRUST_PROXY   = __TRUST_PROXY__;
const USERS_FILE    = '__USERS_FILE__';  // '' => auth/users.php beside this file
const STATE_DIR     = '__STATE_DIR__';   // '' => auth/ratelimit/ beside this file
// TLS-terminating gateway addresses (IPs/CIDRs). Their REMOTE_ADDR is shared by
// every visitor, so the per-IP lockout is skipped for them; per-user lockout still applies.
const HTTPS_PROXIES = __HTTPS_PROXIES__;
// The one account whose password the Settings page may change ('' disables it).
const PASSWORD_CHANGE_USER = '__PASSWORD_CHANGE_USER__';
const ADMIN_CONTACT        = '__ADMIN_CONTACT__';
const MIN_PASSWORD_CHARS   = 12;

// ---- Rate-limit policy ----------------------------------------------------
const RL_MAX_FAILS  = 5;          // failures within RL_WINDOW that trigger a lock
const RL_WINDOW     = 15 * 60;
const RL_BASE_LOCK  = 15 * 60;    // first lock; doubles on each later lockout
const RL_MAX_LOCK   = 24 * 3600;  // cap; also the quiet period after which doubling resets
const FAIL_DELAY_US = 500000;

// bcrypt hash of a random string nobody knows: verified against when the
// username does not exist, so unknown users cost the same time as known ones.
const DUMMY_HASH = '$2y$12$/ntNZ7ivWZUb6SJnH6Dr8.q2PPIfPx/sFje7ofNVgK8CCFZsh64YW';

define('USERS_PATH', USERS_FILE !== '' ? USERS_FILE : __DIR__ . '/auth/users.php');
define('STATE_PATH', STATE_DIR  !== '' ? STATE_DIR  : __DIR__ . '/auth/ratelimit');
// Passwords changed on the Settings page. Kept with the rate-limit state, which
// rebuilds never touch; an entry applies only while users.php still holds the
// hash it replaced, so a new hash deployed via site.json takes precedence.
define('OVERRIDES_PATH', STATE_PATH . '/passwords.json');

// ---- Session --------------------------------------------------------------
ini_set('session.use_strict_mode', '1');
ini_set('session.use_only_cookies', '1');
session_set_cookie_params([
    'lifetime' => 0,
    'path'     => REWRITE_BASE,
    'secure'   => true,
    'httponly' => true,
    'samesite' => 'Strict',
]);
session_start();

// Idle timeout
if (!empty($_SESSION['authed'])) {
    if (time() - (int) ($_SESSION['last_activity'] ?? 0) > SESSION_HOURS * 3600) {
        $_SESSION = [];
        session_regenerate_id(true);
    } else {
        $_SESSION['last_activity'] = time();
    }
}

// Sessions from before a password change on the Settings page are signed out.
if (!empty($_SESSION['authed'])) {
    $sessUser = $_SESSION['user'] ?? null;
    try {
        $changedAt = is_string($sessUser) ? password_changed_at($sessUser) : 0;
    } catch (Throwable $e) {
        $changedAt = PHP_INT_MAX;  // fail closed
    }
    if (!is_string($sessUser) || (int) ($_SESSION['login_at'] ?? 0) < $changedAt) {
        $_SESSION = [];
        session_regenerate_id(true);
    }
}

if (empty($_SESSION['csrf'])) {
    $_SESSION['csrf'] = bin2hex(random_bytes(32));
}

function csrf_ok(): bool
{
    $t = $_POST['_csrf'] ?? null;
    return is_string($t) && hash_equals($_SESSION['csrf'], $t);
}

// ---- Rate limiting (file-based; one small JSON file per hashed key) -------
function client_ip(): string
{
    $ip = (string) ($_SERVER['REMOTE_ADDR'] ?? '');
    if (TRUST_PROXY && !empty($_SERVER['HTTP_X_FORWARDED_FOR'])) {
        // Rightmost entry is the one appended by our own proxy; the rest are client-supplied.
        $parts = array_map('trim', explode(',', (string) $_SERVER['HTTP_X_FORWARDED_FOR']));
        $cand  = end($parts);
        if (filter_var($cand, FILTER_VALIDATE_IP)) {
            $ip = $cand;
        }
    }
    return $ip;
}

function ip_in_cidrs(string $ip, array $cidrs): bool
{
    $bin = @inet_pton($ip);
    if ($bin === false) {
        return false;
    }
    foreach ($cidrs as $cidr) {
        [$net, $len] = array_pad(explode('/', $cidr, 2), 2, null);
        $netBin = @inet_pton($net);
        if ($netBin === false || strlen($netBin) !== strlen($bin)) {
            continue;
        }
        $bits  = $len === null ? strlen($bin) * 8 : (int) $len;
        $bytes = intdiv($bits, 8);
        $rem   = $bits % 8;
        if (strncmp($bin, $netBin, $bytes) !== 0) {
            continue;
        }
        if ($rem === 0 || ((ord($bin[$bytes]) ^ ord($netBin[$bytes])) & (0xFF << (8 - $rem)) & 0xFF) === 0) {
            return true;
        }
    }
    return false;
}

function rl_path(string $key): string
{
    return STATE_PATH . '/' . hash('sha256', $key) . '.json';
}

function rl_state_writable(): bool
{
    if (!is_dir(STATE_PATH)) {
        @mkdir(STATE_PATH, 0700, true);
    }
    return is_dir(STATE_PATH) && is_writable(STATE_PATH);
}

// Seconds remaining on the key's lock (0 if not locked).
function rl_locked_for(string $key, int $now): int
{
    $path = rl_path($key);
    if (!file_exists($path)) {
        return 0;
    }
    $fh = @fopen($path, 'r');
    if ($fh === false || !flock($fh, LOCK_SH)) {
        throw new RuntimeException('rate-limit state unreadable');
    }
    $st = json_decode((string) stream_get_contents($fh), true);
    flock($fh, LOCK_UN);
    fclose($fh);
    $until = is_array($st) ? (int) ($st['locked_until'] ?? 0) : 0;
    return max(0, $until - $now);
}

// Record one failure; returns the lock duration if this failure triggered a lockout, else 0.
function rl_fail(string $key, int $now): int
{
    $fh = @fopen(rl_path($key), 'c+');
    if ($fh === false || !flock($fh, LOCK_EX)) {
        throw new RuntimeException('rate-limit state unwritable');
    }
    try {
        $st = json_decode((string) stream_get_contents($fh), true);
        if (!is_array($st)) {
            $st = [];
        }
        $st += ['fails' => [], 'locked_until' => 0, 'lockouts' => 0];
        if ($st['lockouts'] > 0 && $now - (int) $st['locked_until'] > RL_MAX_LOCK) {
            $st['lockouts'] = 0;
        }
        $st['fails']   = array_values(array_filter((array) $st['fails'], fn($t) => (int) $t > $now - RL_WINDOW));
        $st['fails'][] = $now;
        $lock = 0;
        if (count($st['fails']) >= RL_MAX_FAILS) {
            $lock = (int) min(RL_BASE_LOCK * (2 ** (int) $st['lockouts']), RL_MAX_LOCK);
            $st['locked_until'] = $now + $lock;
            $st['lockouts']++;
            $st['fails'] = [];
        }
        if (!ftruncate($fh, 0) || !rewind($fh) || fwrite($fh, json_encode($st)) === false) {
            throw new RuntimeException('rate-limit state unwritable');
        }
        fflush($fh);
        return $lock;
    } finally {
        flock($fh, LOCK_UN);
        fclose($fh);
    }
}

function rl_clear(string $key): void
{
    $path = rl_path($key);
    if (file_exists($path) && !@unlink($path)) {
        throw new RuntimeException('rate-limit state unwritable');
    }
}

function rl_log_lockout(string $ip, string $user, string $which, int $secs): void
{
    $line = sprintf("%s\tip=%s\tuser=%s\tkey=%s\tlocked_for=%ds\n",
        date('c'), $ip, json_encode($user, JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE), $which, $secs);
    @file_put_contents(STATE_PATH . '/lockouts.log', $line, FILE_APPEND | LOCK_EX);
}

// ---- Users and Settings-page password overrides --------------------------
function base_users(): array
{
    static $users = null;
    if ($users === null) {
        $users = is_readable(USERS_PATH) ? require USERS_PATH : [];
        if (!is_array($users)) {
            $users = [];
        }
    }
    return $users;
}

function read_overrides(): array
{
    if (!file_exists(OVERRIDES_PATH)) {
        return [];
    }
    $fh = @fopen(OVERRIDES_PATH, 'r');
    if ($fh === false || !flock($fh, LOCK_SH)) {
        throw new RuntimeException('password overrides unreadable');
    }
    $o = json_decode((string) stream_get_contents($fh), true);
    flock($fh, LOCK_UN);
    fclose($fh);
    return is_array($o) ? $o : [];
}

// Overrides that still apply: the user exists and users.php holds the hash each replaced.
function active_overrides(): array
{
    $base = base_users();
    $out  = [];
    foreach (read_overrides() as $u => $o) {
        if (isset($base[$u], $o['hash'], $o['replaces'])
            && hash_equals((string) $o['replaces'], hash('sha256', (string) $base[$u]))) {
            $out[$u] = $o;
        }
    }
    return $out;
}

function load_users(): array
{
    $users = base_users();
    foreach (active_overrides() as $u => $o) {
        $users[$u] = (string) $o['hash'];
    }
    return $users;
}

function password_changed_at(string $user): int
{
    return (int) (active_overrides()[$user]['changed_at'] ?? 0);
}

function write_override(string $user, string $hash, int $now, string $actor): void
{
    $fh = @fopen(OVERRIDES_PATH, 'c+');
    if ($fh === false || !flock($fh, LOCK_EX)) {
        throw new RuntimeException('password overrides unwritable');
    }
    try {
        $o = json_decode((string) stream_get_contents($fh), true);
        if (!is_array($o)) {
            $o = [];
        }
        $o[$user] = [
            'hash'       => $hash,
            'replaces'   => hash('sha256', (string) base_users()[$user]),
            'changed_at' => $now,
            'changed_by' => $actor,
        ];
        if (!ftruncate($fh, 0) || !rewind($fh) || fwrite($fh, json_encode($o)) === false) {
            throw new RuntimeException('password overrides unwritable');
        }
        fflush($fh);
    } finally {
        flock($fh, LOCK_UN);
        fclose($fh);
    }
}

// ---- Logout (POST + CSRF only) --------------------------------------------
if ($_SERVER['REQUEST_METHOD'] === 'POST' && ($_POST['_action'] ?? '') === 'logout') {
    if (!csrf_ok()) {
        http_response_code(400);
        exit('Bad request');
    }
    $_SESSION = [];
    setcookie(session_name(), '', [
        'expires'  => time() - 3600,
        'path'     => REWRITE_BASE,
        'secure'   => true,
        'httponly' => true,
        'samesite' => 'Strict',
    ]);
    session_destroy();
    header('Location: ' . REWRITE_BASE);
    exit;
}

// ---- Change the shared account's password (Settings page) ----------------
if ($_SERVER['REQUEST_METHOD'] === 'POST' && ($_POST['_action'] ?? '') === 'change_password') {
    if (empty($_SESSION['authed'])) {
        header('Location: ' . REWRITE_BASE . 'settings.html');
        exit;
    }
    $actor = (string) $_SESSION['user'];
    $cur   = is_string($_POST['current_password'] ?? null) ? $_POST['current_password'] : '';
    $new   = is_string($_POST['new_password'] ?? null) ? $_POST['new_password'] : '';
    $conf  = is_string($_POST['confirm_password'] ?? null) ? $_POST['confirm_password'] : '';
    $now   = time();
    $err   = null;
    try {
        $users = load_users();
        if (PASSWORD_CHANGE_USER === '' || !isset($users[PASSWORD_CHANGE_USER])) {
            $err = 'Password changes are not available on this site.';
        } elseif (!csrf_ok()) {
            $err = 'Your form expired. Please try again.';
        } elseif (!rl_state_writable()) {
            $err = 'Password changes are unavailable right now. Please try again later.';
        } elseif (rl_locked_for('user:' . $actor, $now) > 0) {
            $err = 'Too many incorrect attempts. Please try again later.';
        } elseif (!password_verify($cur, (string) ($users[$actor] ?? DUMMY_HASH)) || !isset($users[$actor])) {
            $secs = rl_fail('user:' . $actor, $now);
            if ($secs > 0) {
                rl_log_lockout(client_ip(), $actor, 'user', $secs);
            }
            usleep(FAIL_DELAY_US);
            $err = 'Your current password is incorrect.';
        } elseif ($new !== $conf) {
            $err = 'The two new passwords do not match.';
        } elseif (preg_match_all('/./su', $new) < MIN_PASSWORD_CHARS) {
            $err = 'The new password must be at least ' . MIN_PASSWORD_CHARS . ' characters long.';
        } elseif (strlen($new) > 72) {
            $err = 'The new password is too long (72 bytes at most).';
        } elseif (password_verify($new, (string) $users[PASSWORD_CHANGE_USER])) {
            $err = 'The new password must be different from the current one.';
        } elseif (strtolower($new) === PASSWORD_CHANGE_USER) {
            $err = 'The new password must not be the username.';
        } else {
            write_override(PASSWORD_CHANGE_USER, password_hash($new, PASSWORD_BCRYPT, ['cost' => 12]), $now, $actor);
            rl_clear('user:' . PASSWORD_CHANGE_USER);
            @file_put_contents(STATE_PATH . '/password-changes.log', sprintf("%s\tip=%s\tuser=%s\tchanged_by=%s\n",
                date('c'), client_ip(), PASSWORD_CHANGE_USER, json_encode($actor, JSON_UNESCAPED_SLASHES)), FILE_APPEND | LOCK_EX);
            session_regenerate_id(true);
            $_SESSION['login_at'] = $now;  // keep this session; all older ones are signed out
            $_SESSION['csrf']     = bin2hex(random_bytes(32));
        }
    } catch (Throwable $e) {
        error_log('gate.php: ' . $e->getMessage());
        $err = 'Password changes are unavailable right now. Please try again later.';
    }
    $_SESSION['flash'] = $err === null
        ? ['ok', 'Password changed. Everyone else signed in as ' . PASSWORD_CHANGE_USER . ' has been signed out.']
        : ['error', $err];
    header('Location: ' . REWRITE_BASE . 'settings.html');
    exit;
}

// ---- Login ----------------------------------------------------------------
$loginError = false;
if ($_SERVER['REQUEST_METHOD'] === 'POST') {
    $user = strtolower(trim(is_string($_POST['username'] ?? null) ? $_POST['username'] : ''));
    $pass = is_string($_POST['password'] ?? null) ? $_POST['password'] : '';
    $ip   = client_ip();
    $now  = time();

    try {
        $users = load_users();
    } catch (Throwable $e) {
        error_log('gate.php: ' . $e->getMessage());
        $users = [];  // fail closed
    }
    $known = array_key_exists($user, $users);
    // Always run one bcrypt verification so response time does not reveal whether the user exists.
    $valid = password_verify($pass, $known ? (string) $users[$user] : DUMMY_HASH) && $known;

    $ok = false;
    try {
        if (csrf_ok() && rl_state_writable()) {
            $userKey = 'user:' . $user;
            $keys    = ['user' => $userKey];
            if (!ip_in_cidrs($ip, HTTPS_PROXIES)) {
                $keys['ip'] = 'ip:' . $ip;
            }
            $locked = false;
            foreach ($keys as $key) {
                $locked = $locked || rl_locked_for($key, $now) > 0;
            }
            if ($valid && !$locked) {
                rl_clear($userKey);
                $ok = true;
            } elseif (!$locked) {
                foreach ($keys as $which => $key) {
                    $secs = rl_fail($key, $now);
                    if ($secs > 0) {
                        rl_log_lockout($ip, $user, $which, $secs);
                    }
                }
            }
        }
    } catch (Throwable $e) {
        error_log('gate.php: ' . $e->getMessage());
        $ok = false;  // fail closed
    }

    if ($ok) {
        session_regenerate_id(true);
        $_SESSION['authed']        = true;
        $_SESSION['user']          = $user;
        $_SESSION['login_at']      = $now;
        $_SESSION['last_activity'] = $now;
        $_SESSION['csrf']          = bin2hex(random_bytes(32));
        $dest = is_string($_POST['_dest'] ?? null) ? $_POST['_dest'] : '';
        $dest = ltrim(preg_replace('#\.\.+#', '', $dest), '/');
        $dest = preg_replace('#/+#', '/', $dest);
        header('Location: ' . REWRITE_BASE . $dest);
        exit;
    }
    usleep(FAIL_DELAY_US);
    $loginError = true;
}

// Show the login form if not authenticated, or the sign-out card on ?logout
$showLogout = !empty($_SESSION['authed']) && isset($_GET['logout']);
if (empty($_SESSION['authed']) || $showLogout) {
    $dest = htmlspecialchars(is_string($_GET['_file'] ?? null) ? $_GET['_file'] : '', ENT_QUOTES);
    $csrf = htmlspecialchars($_SESSION['csrf'], ENT_QUOTES);
    ?>
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title><?= $showLogout ? 'Sign out' : 'Sign in' ?></title>
<style>
  *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
    background: #f0f2f5;
    min-height: 100vh;
    display: flex;
    align-items: center;
    justify-content: center;
  }
  .card {
    background: #fff;
    border-radius: 10px;
    box-shadow: 0 4px 24px rgba(0,0,0,.08);
    padding: 2.5rem 2.5rem 2rem;
    width: 100%;
    max-width: 380px;
  }
  h1 { font-size: 1.5rem; font-weight: 600; color: #1a1a2e; margin-bottom: 1.75rem; }
  label { display: block; font-size: .8rem; font-weight: 500; color: #666; margin-bottom: .35rem; letter-spacing: .03em; text-transform: uppercase; }
  input[type=text], input[type=password] {
    display: block; width: 100%;
    padding: .65rem .9rem;
    border: 1.5px solid #ddd;
    border-radius: 6px;
    font-size: 1rem;
    color: #222;
    margin-bottom: 1.1rem;
    transition: border-color .15s, box-shadow .15s;
  }
  input:focus { outline: none; border-color: #4a80d9; box-shadow: 0 0 0 3px rgba(74,128,217,.15); }
  button {
    display: block; width: 100%;
    padding: .75rem;
    background: #4a80d9;
    color: #fff;
    border: none;
    border-radius: 6px;
    font-size: 1rem;
    font-weight: 500;
    cursor: pointer;
    transition: background .15s;
    margin-top: .25rem;
  }
  button:hover { background: #3568c0; }
  .error {
    background: #fef0f0;
    border: 1px solid #f5c6c6;
    color: #c0392b;
    font-size: .875rem;
    border-radius: 6px;
    padding: .6rem .9rem;
    margin-bottom: 1.1rem;
  }
</style>
</head>
<body>
<div class="card">
<?php if ($showLogout): ?>
  <h1>Sign out</h1>
  <form method="POST">
    <input type="hidden" name="_action" value="logout">
    <input type="hidden" name="_csrf" value="<?= $csrf ?>">
    <button type="submit">Sign out</button>
  </form>
<?php else: ?>
  <h1>Sign in</h1>
  <?php if ($loginError): ?>
  <div class="error">Invalid username or password. Please try again.</div>
  <?php endif; ?>
  <form method="POST" autocomplete="on">
    <input type="hidden" name="_dest" value="<?= $dest ?>">
    <input type="hidden" name="_csrf" value="<?= $csrf ?>">
    <label for="u">Username</label>
    <input type="text" id="u" name="username" autocomplete="username" autofocus spellcheck="false">
    <label for="p">Password</label>
    <input type="password" id="p" name="password" autocomplete="current-password">
    <button type="submit">Sign in</button>
  </form>
<?php endif; ?>
</div>
</body>
</html>
    <?php
    exit;
}

// Authenticated — serve the requested file
$rel = $_GET['_file'] ?? '';
$rel = ltrim($rel, '/');
$rel = preg_replace('#\.\.+#', '', $rel);
$rel = preg_replace('#/+#',    '/', $rel);

if ($rel === '' || $rel === 'gate.php') {
    $rel = 'index.html';
}

$base = realpath(__DIR__);
$full = realpath(__DIR__ . '/' . $rel);

// Prevent directory traversal
if ($full === false || (strpos($full, $base . DIRECTORY_SEPARATOR) !== 0 && $full !== $base)) {
    http_response_code(403);
    exit('Forbidden');
}

if (!is_file($full)) {
    http_response_code(404);
    exit('Not found');
}

// Settings page: the built settings.html is a shell; its body is filled in here.
if ($rel === 'settings.html' && PASSWORD_CHANGE_USER !== '' && is_file($full)) {
    $flash = $_SESSION['flash'] ?? null;
    unset($_SESSION['flash']);
    header('Content-Type: text/html; charset=utf-8');
    header('Cache-Control: no-store');
    echo str_replace('<!--SETTINGS-->', render_settings($flash), (string) file_get_contents($full));
    exit;
}

// Never serve credentials, rate-limit state, config, dotfiles, PHP, logs or the .qdpx
$inside = substr($full, strlen($base) + 1);
if (preg_match('#^auth/|(^|/)\.|(^|/)users\.php$|(^|/)site\.json$|\.(php|log|qdpx)$#i', $inside)) {
    http_response_code(403);
    exit('Forbidden');
}

$ext  = strtolower(pathinfo($full, PATHINFO_EXTENSION));
$mime = [
    'html'  => 'text/html; charset=utf-8',
    'css'   => 'text/css',
    'js'    => 'application/javascript',
    'png'   => 'image/png',
    'jpg'   => 'image/jpeg',
    'jpeg'  => 'image/jpeg',
    'gif'   => 'image/gif',
    'svg'   => 'image/svg+xml',
    'ico'   => 'image/x-icon',
    'woff'  => 'font/woff',
    'woff2' => 'font/woff2',
    'ttf'   => 'font/ttf',
    'eot'   => 'application/vnd.ms-fontobject',
    'pdf'   => 'application/pdf',
    'json'  => 'application/json',
    'xml'   => 'application/xml',
    'txt'   => 'text/plain',
][$ext] ?? 'application/octet-stream';

header('Content-Type: ' . $mime);
header('Content-Length: ' . filesize($full));
readfile($full);

function h(string $s): string
{
    return htmlspecialchars($s, ENT_QUOTES, 'UTF-8');
}

function render_settings(?array $flash): string
{
    $user    = (string) ($_SESSION['user'] ?? '');
    $pcu     = PASSWORD_CHANGE_USER;
    $csrf    = h($_SESSION['csrf']);
    $isPcu   = $user === $pcu;
    $fmt     = fn(int $t): string => date('j F Y, g:i a', $t);
    try {
        $o = active_overrides()[$pcu] ?? null;
    } catch (Throwable $e) {
        $o = null;
    }
    $changed = $o ? $fmt((int) $o['changed_at']) : 'Not yet changed on this page';
    $curLbl  = $isPcu ? 'Current password' : 'Your own password (' . h($user) . ')';
    $out = '';
    if ($flash) {
        $out .= '<div class="st-flash st-' . ($flash[0] === 'ok' ? 'ok' : 'err') . '" role="status">' . h((string) $flash[1]) . '</div>';
    }
    $out .= '<section class="st-card"><h2>Account</h2><dl class="st-dl">'
        . '<dt>Signed in as</dt><dd>' . h($user) . '</dd>'
        . '<dt>Signed in at</dt><dd>' . h($fmt((int) ($_SESSION['login_at'] ?? time()))) . '</dd>'
        . '<dt>Automatic sign-out</dt><dd>After ' . h((string) SESSION_HOURS) . ' hours without activity</dd>'
        . '<dt>Connection</dt><dd>Encrypted (HTTPS)</dd></dl>'
        . '<form method="POST" class="st-inline"><input type="hidden" name="_action" value="logout">'
        . '<input type="hidden" name="_csrf" value="' . $csrf . '">'
        . '<button type="submit" class="st-btn st-btn-quiet">Sign out</button></form></section>';

    $out .= '<section class="st-card"><h2>Change password</h2>'
        . '<p>This changes the password of the shared <strong>' . h($pcu) . '</strong> account, used by everyone on the team.'
        . ($isPcu ? '' : ' You are signed in as ' . h($user) . ', so confirm with your own password; your own password is not changed.')
        . '</p><dl class="st-dl"><dt>Password last changed</dt><dd>' . h($changed) . '</dd></dl>'
        . '<form method="POST" class="st-form" autocomplete="off">'
        . '<input type="hidden" name="_action" value="change_password">'
        . '<input type="hidden" name="_csrf" value="' . $csrf . '">'
        . '<input type="text" name="username" value="' . h($pcu) . '" autocomplete="username" hidden readonly>'
        . '<label for="st-cur">' . $curLbl . '</label>'
        . '<input type="password" id="st-cur" name="current_password" autocomplete="current-password" required>'
        . '<label for="st-new">New password</label>'
        . '<input type="password" id="st-new" name="new_password" autocomplete="new-password" minlength="' . MIN_PASSWORD_CHARS . '" required>'
        . '<label for="st-conf">Confirm new password</label>'
        . '<input type="password" id="st-conf" name="confirm_password" autocomplete="new-password" minlength="' . MIN_PASSWORD_CHARS . '" required>'
        . '<label class="st-check"><input type="checkbox" id="st-show"> Show passwords</label>'
        . '<button type="submit" class="st-btn">Change password</button></form>'
        . '<ul class="st-tips">'
        . '<li>At least ' . MIN_PASSWORD_CHARS . ' characters. Passwords are case-sensitive: capitals must match exactly.</li>'
        . '<li>A passphrase of four or more unrelated words is strong and easy to remember.</li>'
        . '<li>After the change, everyone else using <strong>' . h($pcu) . '</strong> is signed out and needs the new password. Share it in person or by phone, not by email or chat.</li>'
        . '</ul></section>';

    $out .= '<section class="st-card"><h2>Security notes</h2><ul class="st-tips">'
        . '<li>After 5 incorrect sign-in attempts within 15 minutes an account is locked for 15 minutes, and for longer if it keeps happening. The correct password is refused until the lock ends.</li>'
        . '<li>Passwords are stored only as one-way hashes: nobody, including the administrator, can look one up. A forgotten password can only be replaced.</li>'
        . '<li>Do not share the password outside the approved team, and sign out on shared or public computers.</li>'
        . (ADMIN_CONTACT !== '' ? '<li>Locked out or need help? Contact the site administrator, <a href="mailto:' . h(ADMIN_CONTACT) . '">' . h(ADMIN_CONTACT) . '</a>.</li>' : '')
        . '</ul></section>';
    return $out;
}
