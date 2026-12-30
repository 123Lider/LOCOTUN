"""LOCOTUN integrated client.

Place this file and an extensionless JSON file named ``token`` beside your
application's run.py/server.py. Import ``start_tunnel()`` from that entrypoint.
"""
from __future__ import annotations
import asyncio, base64, json, logging, os, threading, sys
from pathlib import Path
from urllib.parse import urlparse
import httpx
import websockets

log = logging.getLogger("locotun.client")

class Tunnel:
    def __init__(self, local_url: str | None, control_url: str, token: str, reconnect_max: float = 30.0):
        self.local_url = local_url.rstrip("/") if local_url else None
        self.control_url = control_url.rstrip("/")
        self.token = token
        self.reconnect_max = reconnect_max
        self.status = "offline"
        self._stop = threading.Event()
        self._thread = None
        self._request_slots = asyncio.Semaphore(32)
        self._send_lock = asyncio.Lock()
        self._browser_sockets = {}

    def start(self) -> "Tunnel":
        if self._thread and self._thread.is_alive():
            return self
        self._thread = threading.Thread(target=lambda: asyncio.run(self._run()), name="locotun-tunnel", daemon=True)
        self._thread.start()
        return self

    def shutdown(self, timeout: float = 5.0) -> None:
        self._stop.set()
        if self._thread and self._thread is not threading.current_thread():
            self._thread.join(timeout)
        self.status = "offline"

    async def _run(self):
        parsed = urlparse(self.control_url)
        scheme = "wss" if parsed.scheme == "https" else "ws"
        endpoint = f"{scheme}://{parsed.netloc}/tunnel/connect"
        delay = 1.0
        while not self._stop.is_set():
            try:
                async with websockets.connect(endpoint, additional_headers={"Authorization": f"Bearer {self.token}"}, ping_interval=20, ping_timeout=20, max_size=20 * 1024 * 1024) as ws:
                    self.status, delay = "online", 1.0
                    log.info("LOCOTUN tunnel connected to %s", self.control_url)
                    async for raw in ws:
                        message = json.loads(raw)
                        if message.get("type") == "config":
                            self.local_url = message["local_url"].rstrip("/")
                            log.info("LOCOTUN tunnel configured for server %s", message.get("server_id"))
                            continue
                        if message.get("type") == "request":
                            if not self.local_url:
                                raise RuntimeError("Control server did not provide local service configuration")
                            asyncio.create_task(self._handle_websocket(ws, message) if message.get("websocket") else self._handle_request(ws, message))
                        elif message.get("type") == "frame":
                            socket = self._browser_sockets.get(message.get("id"))
                            if socket:
                                data = base64.b64decode(message.get("body", ""), validate=True)
                                await socket.send(data.decode("utf-8") if message.get("kind") == "text" else data)
                        elif message.get("type") == "close":
                            socket = self._browser_sockets.pop(message.get("id"), None)
                            if socket:
                                await socket.close()
            except Exception as exc:
                if self._stop.is_set(): break
                self.status = "reconnecting"
                log.warning("LOCOTUN tunnel disconnected: %s; retrying in %.1fs", exc, delay)
                await asyncio.sleep(delay)
                delay = min(delay * 2, self.reconnect_max)
        self.status = "offline"
        log.info("LOCOTUN tunnel stopped")

    async def _handle_request(self, ws, message):
        async with self._request_slots:
            try:
                url = self.local_url + message["path"] + (("?" + message["query"]) if message.get("query") else "")
                headers = dict(message.get("headers") or {})
                headers["host"] = urlparse(self.local_url).netloc
                async with httpx.AsyncClient(follow_redirects=False, timeout=60) as client:
                    response = await client.request(message["method"], url, headers=headers, content=base64.b64decode(message.get("body", "")))
                if len(response.content) > 10 * 1024 * 1024:
                    raise ValueError("Local response exceeds tunnel limit")
                result = {"type": "response", "id": message["id"], "status": response.status_code,
                          "headers": list(response.headers.multi_items()), "body": base64.b64encode(response.content).decode()}
            except Exception:
                result = {"type": "response", "id": message.get("id", ""), "status": 502,
                          "headers": [["content-type", "text/plain"]], "body": base64.b64encode(b"Local service unavailable.").decode()}
            async with self._send_lock:
                await ws.send(json.dumps(result))

    async def _handle_websocket(self, ws, message):
        socket = None
        request_id = message.get("id", "")
        try:
            parsed = urlparse(self.local_url)
            scheme = "wss" if parsed.scheme == "https" else "ws"
            url = f"{scheme}://{parsed.netloc}{message.get('path', '/')}{('?' + message['query']) if message.get('query') else ''}"
            headers = dict(message.get("headers") or {})
            headers["host"] = parsed.netloc
            socket = await websockets.connect(url, additional_headers=headers, max_size=20 * 1024 * 1024)
            self._browser_sockets[request_id] = socket
            result = {"type": "response", "id": request_id, "status": 101,
                      "headers": [["content-type", "application/octet-stream"]], "body": ""}
            async with self._send_lock:
                await ws.send(json.dumps(result))
            while True:
                item = await socket.recv()
                kind = "text" if isinstance(item, str) else "binary"
                data = item.encode() if isinstance(item, str) else item
                async with self._send_lock:
                    await ws.send(json.dumps({"type": "frame", "id": request_id, "kind": kind,
                                              "body": base64.b64encode(data).decode()}))
        except Exception as exc:
            result = {"type": "response", "id": request_id, "status": 502,
                      "headers": [["content-type", "text/plain"]],
                      "body": base64.b64encode(b"Local WebSocket unavailable.").decode()}
            try:
                async with self._send_lock:
                    await ws.send(json.dumps(result))
            except Exception:
                pass
            log.warning("LOCOTUN local WebSocket failed: %s", exc)
        finally:
            self._browser_sockets.pop(request_id, None)
            if socket:
                try:
                    await socket.close()
                except Exception:
                    pass

def load_token_file(token_path: str | os.PathLike[str] = "token") -> tuple[str, str]:
    """Load ``token`` beside the application's entrypoint, not its CWD.

    An explicit absolute or relative ``token_path`` remains supported for
    backwards compatibility and tests.
    """
    candidate = Path(token_path).expanduser()
    if not candidate.is_absolute() and str(token_path) == "token":
        main = sys.modules.get("__main__")
        entrypoint = getattr(main, "__file__", None) or sys.argv[0]
        candidate = Path(entrypoint).resolve().parent / candidate
    path = candidate.resolve()
    with path.open("r", encoding="utf-8") as handle:
        payload = json.load(handle)
    if not isinstance(payload, dict) or not isinstance(payload.get("control_url"), str) or not isinstance(payload.get("token"), str):
        raise ValueError(f"{path} must contain JSON with control_url and token strings")
    return payload["control_url"], payload["token"]

def start_tunnel(local_url: str | None = None, token_file: str | os.PathLike[str] = "token", control_url: str | None = None, token: str | None = None) -> Tunnel:
    """Start a non-blocking tunnel using ``token`` or the extensionless JSON file.

    The optional control_url/token arguments preserve the original API.
    """
    if token is None and control_url is not None and isinstance(token_file, str) and token_file.startswith("lct_"):
        token = token_file
    if token is None or control_url is None:
        control_url, token = load_token_file(token_file)
    local_url = local_url or os.getenv("LOCOTUN_LOCAL_URL")
    return Tunnel(local_url, control_url, token).start()
