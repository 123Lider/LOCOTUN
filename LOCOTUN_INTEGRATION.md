# LOCOTUN application integration

## 1. Copy the client

Copy the repository-root `locotun_client.py` from the dashboard download directly beside the application's `run.py` or `server.py`. Copy the extensionless file named `token` into the same application root. Do not rename it to `token.json`.

## 2. Obtain the token file

Start LOCOTUN with `python run.py`, sign in, open a project, create or regenerate a server token, then use **Download token file**. Save the downloaded file as exactly `token` beside your application entrypoint. The file has this JSON shape:

```json
{"control_url":"http://127.0.0.1:8000","token":"YOUR_SERVER_TOKEN"}
```

The token is shown once. LOCOTUN stores only its SHA-256 hash. Each server has an independent token. Never commit `token` to source control.

## 3. Exact integration

Start your local web server normally, then call the client without blocking startup:

```python
from locotun_client import start_tunnel

# Your existing application starts its normal HTTP server first.
tunnel = start_tunnel()

try:
    serve_application()
finally:
    tunnel.shutdown()
```

The client reads `control_url` and `token` from `token`, then receives the server-specific local service URL over the authenticated WebSocket handshake. It opens a persistent outbound WebSocket, sends heartbeat pings, reconnects in the background with exponential backoff, logs connection state, and does not require a separate tunnel terminal process.

## 4. Start and verify locally

```bash
python run.py
# in your application environment:
python your_app/run.py
```

Open the project URL shown in the dashboard, for example `http://127.0.0.1:8000/USERNAME/PROJECT_SLUG`. Localhost URLs are not public internet URLs. Stopping the application should make the gateway return an offline response.

## 5. Troubleshooting

- **Token file not found:** confirm the file is named `token`, is beside the entrypoint, and contains valid JSON.
- **Authentication rejected:** regenerate the server token and download a fresh file. A regenerated token invalidates the previous token.
- **Offline:** confirm the local service URL and that the application calls `start_tunnel()` after starting the service.
- **Wrong project:** each server token belongs to exactly one server and project. Download the file from the intended project.
- **No public access:** `127.0.0.1` and `localhost` are local-only. Deploy the control server to a VPS for internet access.

## 6. Localhost to VPS migration

Set `BASE_URL=https://your-domain.example`, `TRUSTED_HOSTS=your-domain.example`, `SESSION_HTTPS_ONLY=true`, and a strong `SECRET_KEY` in the control server environment. Configure DNS, firewall rules, and an HTTPS reverse proxy that supports WebSocket upgrades. Download a fresh token file after changing `BASE_URL`; no source-code change is required. Existing database IDs, project URLs, server IDs, and token relationships remain intact.
