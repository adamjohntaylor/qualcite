# Deploying and redeploying a gated site

The runbook that came out of hardening and redeploying the jaf site (September 2026). Follow it whenever a site is published, rebuilt in place, or has its auth changed.

## Before the first build

1. **Keep the `.qdpx` outside the web root.** A `.qdpx` holds the whole corpus, codebook and codings. The gate refuses `*.qdpx`, but a copy under the site directory is one misconfiguration away from being downloadable. The build warns if it finds the input inside the output directory.
2. **Decide who needs access, and give each person their own login where the data is confidential.** A shared login (e.g. `teammember`) cannot enforce a "named researchers only" condition or show who signed in. If a shared account is used, set `auth.password_change_user` so the team can replace its password from the Settings page.
3. **Store passwords only as hashes.** Use `scripts/hash_password.py` (hidden prompt) and paste the `$2y$` hash into `site.json`. Never put plaintext in `site.json`, a spec file, a commit, or a chat.
4. **Set up the reserve administrator once per machine:** `build_site.py --set-admin-password`. The user has to run it in their own terminal, because the prompt is hidden and needs a keyboard.

## Find out how the host serves the site

Answer these before choosing `auth` settings; guessing wrong either loops the HTTPS redirect or locks everyone out.

- **Which user does PHP run as?** `ps -eo user,comm | grep -E 'apache2|php-fpm'`. If it is not the file owner (e.g. Apache mod_php runs as `www-data`), set `auth.web_group` to PHP's group. Without it `users.php` (0600) is unreadable and the rate-limit directory (0700) is unwritable, and the gate fails closed (nobody can sign in).
- **Is `.htaccess` honoured?** The site's `<Directory>` needs `AllowOverride All` (or at least FileInfo, AuthConfig, Limit). `mod_rewrite` and `mod_headers` must be enabled.
- **Where is HTTPS terminated?** Check whether the host itself listens on 443 (`ss -ltn`). If users reach the site through a gateway on another hostname, probe what the gateway forwards. Put a throwaway PHP file (random name; answers only with a secret token) next to the site, and print `REMOTE_ADDR`, `HTTPS`, `HTTP_HOST` and every `HTTP_X_FORWARDED_*`. Request it through the gateway about 40 times to see every gateway node. Delete it straight afterwards.
  - Gateway sends `X-Forwarded-Proto` and *overwrites* `X-Forwarded-For` → set `trust_proxy: true`.
  - Gateway sends neither, or passes a client-supplied `X-Forwarded-For` through unchanged → leave `trust_proxy: false`, list the gateway's addresses in `https_proxies`, and set `public_url`.
- **Is the site reachable from the open internet?** Resolve the hostname against a public resolver (`dig @8.8.8.8 host`). A phone test on mobile data can be misleading (cached pages, a VPN profile, or a different URL); ask for the exact address in the address bar.

## Rebuilding a live site

1. **Dry-run first.** Build into a temporary directory with the site's own `site.json`, then compare with the live site: `diff -rq tmp live`. For pages that differ, compare them with whitespace and `<br>` normalised away. Real content differences mean hand-edits: stop and ask before overwriting. Files only in the live site (old `search.html`, stale `gate.php`) are left untouched by a rebuild; the build warns about them.
2. **Back up the auth files outside the web root** (`.htaccess`, `gate.php`, `site.json`, `auth/users.php`). If an old `gate.php` holds plaintext passwords, redact only the credential values in the backup, and check that the redaction touched nothing else (e.g. the MIME table).
3. **Moving plaintext users to hashes:** read each password from the old `gate.php` and hash it in memory straight into `site.json`. Show the user each username with the *exact case* of its stored password before hashing: the old gate lowercased input, so users may have been typing capitals that will now fail.
4. **Rebuild in place, then verify from outside:**
   ```bash
   python3 scripts/verify_site.py https://public.host/path/site/ --site-dir /path/to/site
   python3 scripts/verify_site.py https://public.host/path/site/ --login someuser   # one real sign-in
   ```
   Without `--login` the verifier makes no sign-in attempts, so it cannot trigger a lockout. Use `--login` for one known account only.
5. **Grep for leftover plaintext** in the site, the skill and the backups. Also delete any scratch builds of confidential corpora (a dry-run copies every transcript into the scratch directory).

## Testing gate changes before they reach a live site

- `php -S` ignores `.htaccess`, so it tests the gate's PHP only (request `gate.php?_file=index.html` directly). The port may already be taken by Apache (8080 was), in which case use another.
- To test `.htaccess` and a gateway for real, build a throwaway site into a randomly named subdirectory of a site whose `<Directory>` has `AllowOverride All`, using test users only. Its own `RewriteEngine On` overrides the parent's rules. Delete it afterwards.
- Every test sign-in from one address shares the IP lockout key. Clear the test site's `auth/ratelimit/` between groups of failure tests.

## Adam's server (rs-l-e4ji5i, University of Melbourne research cloud)

- Sites live under `/var/www/qgis/projects/<site>/`, served by Apache 2.4 with mod_php as `www-data`. Files are `attaylo:www-data` in setgid directories, so use `"web_group": "www-data"`.
- The host has a private address (172.26.148.156) and serves plain HTTP only. Its hostname is not in public DNS.
- Public access is via the university's HTTPS gateway: `https://ataylor.apps.cloud.unimelb.edu.au/projects/<site>/`. The gateway forwards the public `Host`. It sends no `X-Forwarded-Proto` or `X-Forwarded-For`, and passes a client-supplied `X-Forwarded-For` through unchanged. It connects from four round-robin nodes, 172.16.232.41–.44. It also redirects public `http://` to `https://` itself. Use:
  ```json
  "rewrite_base": "/projects/<site>/",
  "web_group": "www-data",
  "trust_proxy": false,
  "https_proxies": ["172.16.232.0/24"],
  "public_url": "https://ataylor.apps.cloud.unimelb.edu.au"
  ```
- `qgis-server.conf` gives `AllowOverride All` only to named site directories (fml, servant, jaf, fbl, CollabGenAIWeb). A new site needs its own `<Directory>` block, which needs sudo; the `web-setup` skill covers that.
- Apache's global config sends `Access-Control-Allow-Origin: *` on every response. Browsers will not send the session cookie with such cross-site reads, so it is not exploitable through the gate, but it is looser than a confidential site needs.
