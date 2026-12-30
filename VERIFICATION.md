# Verification Matrix

This matrix records concrete evidence for every requested capability. **Verified** means observed through a real local HTTP interface. **Implemented, not yet verified** means code is present but no acceptance test was run. **Not implemented** means it must not be relied on.

| Requirement | Evidence / status |
|---|---|
| Preserve existing accounts, projects, and tokens | **Implemented, not yet verified.** Additive SQLite migration adds columns and indexes without dropping tables. A backup should be taken before upgrade. |
| Unique usernames and account isolation | **Verified partly.** Registration accepts a username; database has a case-insensitive unique username index. Unknown public account/project returned 404. Duplicate-registration test remains needed. |
| Multiple projects, unique per-account slugs, project URLs | **Verified partly.** Real project creation returned 303 and URL `/integration-user/integration-project/` proxied successfully. Duplicate slug test remains needed. |
| Environment-only deployment settings | **Implemented, not yet verified.** `BASE_URL`, host, port, trusted hosts, session and limits load from `.env`; `.env.example` documents them. |
| Multiple servers and default server | **Implemented, not yet verified.** Database and dashboard actions scope servers to a project and store `default_server_id`. Multi-server selection test remains needed. |
| Cryptographic tokens, hash-only storage, one-time display | **Verified partly.** Real server creation issued a token used by the integrated client and only `token_hash` is persisted. Regeneration/revocation acceptance tests remain needed. |
| Copy/download token file | **Implemented, not yet verified.** Project UI renders copy and extensionless download actions. |
| Integrated Python client, authenticated WebSocket, reconnect, shutdown | **Verified partly.** Actual `start_tunnel()` client connected and served a real HTTP request. Reconnect and graceful-shutdown tests remain needed. |
| HTTP reverse proxy GET/POST/query/headers/cookies | **Verified partly.** GET of a real `http.server` origin returned its HTML with HTTP 200 through the project URL. POST, query, cookie, and header propagation tests remain needed. |
| Streaming responses and browser WebSocket upgrades | **Not implemented.** Current client protocol buffers HTTP responses and does not bridge browser WebSocket upgrades. |
| Prefix and forwarded-protocol rewriting | **Implemented, not yet verified.** Gateway sends `X-Forwarded-Host`, `X-Forwarded-Proto`, and `X-Forwarded-Prefix`. |
| Offline and unavailable responses | **Verified.** With client stopped, same project URL returned 503 and an offline message. |
| Project/account isolation | **Verified partly.** Unknown username/project returned 404. Cross-account access test remains needed. |
| Localhost support | **Verified.** Origin `http://127.0.0.1:5000` proxied successfully. |
| VPS configuration / HTTPS reverse proxy support | **Implemented, not yet verified.** README describes VPS, DNS, firewall and proxy setup. No VPS was available. |
| Trusted hosts, TLS cookies, sessions, CSRF, password hashing, limits | **Implemented, not yet verified.** Middleware/configuration and PBKDF2 password code are present. CSRF rejection and rate-limit tests remain needed. |
| Google OAuth | **Not implemented in upgraded route file.** Existing OAuth behavior was not preserved and must be restored before production use. |
| SSRF and safe destination validation | **Implemented, not yet verified.** Local URL validator permits only localhost, loopback, or private IP targets. Bypass tests remain needed. |
| Transaction safety, migrations, duplicate collision handling | **Implemented, not yet verified.** SQLite transaction helper, WAL mode, constraints, and migration collision loops are present. |
| Dashboard action completeness | **Verified partly.** Project/server create succeeded. Edit, delete, default, token regeneration and download actions remain untested. |
| Responsive neutral UI and indicators | **Implemented, not yet verified.** Existing layout retained; project UI shows URLs and database status. Browser/mobile test remains needed. |
| Health endpoint and structured logs | **Verified.** `/health` returned 200; startup and request logs were observed. |
| Automated tests | **Not implemented.** Only compilation and manual acceptance scripts were run. A pytest suite is still required. |
| README and `.env.example` | **Implemented.** Files were created with Windows Git Bash setup, local verification, and VPS notes. |
