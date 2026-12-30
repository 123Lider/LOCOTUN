# LOCOTUN

LOCOTUN is a self-hosted control plane and reverse tunnel for exposing a local HTTP service at a project URL such as `BASE_URL/username/project-slug`.

> **Localhost is not public internet access.** With `BASE_URL=http://127.0.0.1:8000`, URLs are only reachable from the machine running the control server. Public access requires a VPS, DNS, firewall rules, and an HTTPS reverse proxy.

## Windows 10 installation with Git Bash

```bash
cd ~/desktop/my/LOCOTUN
python -m venv .venv
source .venv/Scripts/activate
pip install -r requirements.txt
cp .env.example .env
# edit .env and set a long random SECRET_KEY
python run.py
```

Open `http://127.0.0.1:8000/register`, register with a unique username, create a project and a server. Use a local URL such as `http://127.0.0.1:5000`.

## Integrate the client into an existing Python app

After creating a server, download both `locotun_client.py` and the extensionless `token` file from the project dashboard. Place both beside your application's `run.py` or `server.py`, then use:

```python
from locotun_client import start_tunnel

tunnel = start_tunnel()
```

The client reads the server-specific `control_url` and token from `token`, then receives the configured local service URL over the authenticated WebSocket handshake. Your existing HTTP server continues running normally. See `LOCOTUN_INTEGRATION.md` for shutdown and troubleshooting.

The client maintains an authenticated outbound WebSocket and retries with exponential backoff. Call `tunnel.shutdown()` during graceful application shutdown.

## Local verification checklist

1. Start a local service, for example `python -m http.server 5000`.
2. Start LOCOTUN and create `username/project-slug` plus a server for `http://127.0.0.1:5000`.
3. Start the integrated client with the newly displayed token.
4. Confirm the server status becomes `online` in the project page.
5. Open `http://127.0.0.1:8000/username/project-slug/` and confirm it displays the local service.
6. Stop the client and confirm the same project URL returns an offline `503` response.

## Multi-domain public routing

Set `LOCOTUN_PUBLIC_DOMAINS` to the complete, platform-verified public origins, for example:

```dotenv
LOCOTUN_PUBLIC_DOMAINS=https://domain1.com,https://domain2.com,http://domain1.com
TRUSTED_PROXIES=127.0.0.1/32
```

Every configured origin serves the same existing `/{username}/{project_slug}` route. Domains are platform configuration only, not project or server records, so adding or removing an origin does not change project IDs, slugs, token hashes, server IDs, or database relationships. Restart the control plane after changing environment configuration. Configure DNS and certificates for each listed hostname at the reverse proxy. Only configure `TRUSTED_PROXIES` for proxy IP ranges you operate, so forwarded Host and protocol headers cannot be supplied by clients. Unknown domains are rejected.

For HTTPS termination, proxy WebSocket upgrades and set `X-Forwarded-Host` and `X-Forwarded-Proto`. If both `http://example.com` and `https://example.com` are configured, LOCOTUN preserves the permitted incoming protocol in generated absolute URLs. Otherwise it uses that domain's configured origin.

## Cloudflare quick tunnel

For a temporary Cloudflare URL, preserve LOCOTUN's Host-header protection and make cloudflared send its upstream request as the local trusted host:

```bat
cloudflared.exe tunnel --url http://localhost:8000 --http-host-header localhost:8000
```

Do not add a wildcard host allow-list for Cloudflare's generated `trycloudflare.com` names. For a permanent Cloudflare custom hostname, add its exact HTTPS origin to `LOCOTUN_PUBLIC_DOMAINS`, configure DNS/TLS at Cloudflare, and restart LOCOTUN.

## VPS deployment

Set `APP_ENV=production`, `BASE_URL=https://your-domain.example`, `SESSION_HTTPS_ONLY=true`, `TRUSTED_HOSTS=your-domain.example`, and a strong unique `SECRET_KEY`. Point DNS to the VPS, allow ports 80/443 in the firewall, and configure Nginx or Caddy to proxy HTTP and WebSocket upgrade traffic to the LOCOTUN process. No source changes are needed when moving from local testing to a VPS.

Run production with a process manager, for example `uvicorn backend.app:app --host 127.0.0.1 --port 8000 --proxy-headers`. Back up `database/locotun.db` before upgrades. Existing accounts, projects, and server token hashes are preserved by additive startup migrations.

## Tests

```bash
python -m py_compile backend/*.py client/*.py
curl http://127.0.0.1:8000/health
```
