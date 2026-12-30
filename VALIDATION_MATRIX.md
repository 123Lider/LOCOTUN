# LOCOTUN Acceptance Validation Matrix

This matrix records observed outcomes rather than inferring production readiness.

| Requirement / public behavior | Concrete check | Observed result |
|---|---|---|
| Public project URL uses `localhost:8000` | `origin_host_integration.py` registers a user, creates a project through the live UI, then loads the project with `Host: localhost:8000` | PASS: rendered `http://localhost:8000/origin-test/origin-project` |
| Public project URL uses `127.0.0.1:8000` | Same live UI flow with `Host: 127.0.0.1:8000` | PASS: rendered loopback URL |
| Configured HTTPS custom origin | Live UI flow from a configured trusted proxy with forwarded host/proto | PASS: rendered `https://example.com/origin-test/origin-project` |
| Invalid host rejection | Live `GET /register` with unconfigured `Host: evil.example` | PASS: HTTP 400 |
| Host injection prevention | Live `GET /register` with `Host: localhost:8000@evil.example` | PASS: HTTP 400 |
| Forwarded headers only from trusted proxy | `origin_host_integration.py` configures `TRUSTED_PROXIES=127.0.0.1/32` before accepting forwarded custom origin | PASS for trusted proxy path. NOT TESTED for an untrusted remote source in this environment. |
| One server per project | Two server creates for one project in `multi_project_integration.py` | PASS: second create rejected |
| Separate projects and services | Two independent live tunnel clients connected to two local services | PASS: each project returns its own service marker |
| Request body/form forwarding | POST to each public project URL | PASS: each upstream received its own form body |
| Cookie/session isolation | Login and session endpoints for each project | PASS: each public cookie session reaches only its matching upstream |
| Loopback upstream | Both live tunnel services use `http://127.0.0.1:<port>` | PASS |
| Basic tunnel authentication/reconnect/limits | Live `live_proxy_test.py` and `live_proxy_remaining.py` against uvicorn, local origin, and integrated tunnel client | PASS: bearer authentication rejection, graceful client disconnect, reconnect recovery, 10 MiB request rejection (413), and oversized upstream response rejection (502). |
| All supported HTTP methods, redirects, static assets, prefix rewriting | Live `live_proxy_test.py` sent GET, POST, PUT, PATCH, DELETE, OPTIONS, HEAD and verified HTML/CSS redirects and cookies. Live `live_proxy_remaining.py` verified JavaScript rewrite and public API path. | PASS: all seven methods, root-relative HTML/CSS/JS rewrite, rewritten redirect, preserved multiple cookies, and direct control login behavior. |
| Upload/download streaming/content encoding | No acceptance test executed | NOT TESTED |
| Application WebSocket proxying | No public WebSocket tunnel route exists in the current implementation and no acceptance test executed | NOT IMPLEMENTED / NOT TESTED |
| Independently reachable private-LAN upstream | Environment did not provide a separate reachable LAN listener | NOT TESTED |
| Canonical public-base precedence | Code inspection only: explicit `PUBLIC_BASE_URL` returns before request-origin construction | NOT ACCEPTANCE TESTED |
| Existing data preservation and timestamped backup | `regression_migration.py` copied the existing database, ran `init_db`, and compared users, projects, server IDs, URLs, and token hashes | PASS: `regression-copy.backup-20261212060234.db`; preservation `4 users, 6 projects, 6 servers`; duplicate names rejected per owner; same name allowed across accounts; second server rejected. |

## Commands with observed completion

```text
.venv\Scripts\python.exe -m compileall -q backend locotun_client.py multi_project_integration.py
.venv\Scripts\python.exe -u multi_project_integration.py
.venv\Scripts\python.exe -u origin_host_integration.py
```

Do not interpret this document as a production-readiness declaration. The explicit NOT TESTED and NOT IMPLEMENTED rows are release blockers for the full compatibility request.

## Explicit requirement coverage not otherwise proven

| Requirement | Evidence / status |
|---|---|
| Strict token-to-project ownership and cross-project leakage prevention | PASS in `multi_project_integration.py`: independently authenticated server tokens route only to their own project and sessions/cookies remained isolated. Direct adversarial token-swap test: NOT TESTED. |
| One active token and one local URL per project | PASS for second-server rejection and migration preservation. Token regeneration is covered by implementation only, not an acceptance test. |
| Tunnel-client upstream reachability validation | Loopback upstream PASS. Connection refusal, DNS failure, and private-LAN address acceptance: NOT TESTED. |
| Request and response streaming, uploads, downloads, content encoding | Request/response size limits PASS. True streaming, multipart upload, binary download, and compressed-response acceptance: NOT TESTED. |
| Public application WebSockets | NOT IMPLEMENTED / NOT TESTED. Current public gateway registers HTTP routes only. |
| Cookie Domain, Path, SameSite, Secure behavior | Multi-project Path/session isolation and multiple Set-Cookie forwarding PASS. SameSite, Secure, and non-root Domain edge cases: NOT TESTED. |
| Absolute URLs and open-redirect prevention | Root-relative redirect rewriting PASS. Absolute upstream Location rewriting and open-redirect adversarial cases: NOT TESTED. |
| Untrusted forwarded headers | Trusted-proxy behavior PASS. A distinct untrusted remote peer cannot be emulated from this local single-host run: NOT TESTED. |
| Dashboard redirects and copy-link display | Dynamic project display and copy control are rendered in the live project page. Redirect target origin and browser clipboard execution: NOT TESTED. |
| Configured custom domains | Trusted custom HTTPS origin display PASS. Public DNS/TLS deployment: NOT TESTED. |
| Database backup before migration and legacy record preservation | PASS: `regression-copy.backup-20261212060234.db`; unchanged 4 users, 6 projects, and 6 servers. |
| Authentication and rate limiting | Registration/login UI exercised; bearer rejection and direct login route PASS. Rate-limit threshold and production secret configuration: NOT TESTED. |
