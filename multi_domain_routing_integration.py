"""Live integration test for verified multi-domain routing.

This starts a real LOCOTUN control plane, one local origin and one persistent
LOCOTUN client. Both configured public names must reach the same project and
server without adding domain-specific database rows.
"""
import asyncio
import os
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent
DB = ROOT / 'database' / 'multi-domain-routing-test.db'
for path in (DB, DB.with_suffix('.db-wal'), DB.with_suffix('.db-shm')):
    try:
        path.unlink()
    except FileNotFoundError:
        pass


class Origin(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == '/redirect':
            self.send_response(302)
            self.send_header('Location', '/next')
            self.end_headers()
            return
        self.send_response(200)
        self.send_header('Content-Type', 'text/plain')
        self.end_headers()
        # This is sent by LOCOTUN after stripping the public Host header.
        self.wfile.write((self.path + '|' + self.headers.get('x-forwarded-host', '')).encode())

    def log_message(self, *_):
        pass


origin = HTTPServer(('127.0.0.1', 5015), Origin)
threading.Thread(target=origin.serve_forever, daemon=True).start()
env = os.environ.copy()
env.update({
    'DATABASE_PATH': 'database/multi-domain-routing-test.db',
    'APP_PORT': '8015',
    'BASE_URL': 'http://127.0.0.1:8015',
    'PUBLIC_BASE_URL': 'http://127.0.0.1:8015',
    # The HTTP/HTTPS duplicate is deliberate: it proves protocol-aware
    # configured origins while one.example and two.example share no project data.
    'LOCOTUN_PUBLIC_DOMAINS': 'https://one.example,http://one.example,https://two.example',
    'TRUSTED_PROXIES': '127.0.0.1/32',
    'SECRET_KEY': 'test-secret',
})
server = subprocess.Popen(
    [sys.executable, '-m', 'uvicorn', 'backend.app:app', '--host', '127.0.0.1', '--port', '8015'],
    cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
)
client = None
tunnel = None
try:
    for _ in range(60):
        try:
            if httpx.get('http://127.0.0.1:8015/health', timeout=1).status_code == 200:
                break
        except httpx.HTTPError:
            time.sleep(.1)
    else:
        raise AssertionError('control plane did not start')

    sys.path.insert(0, str(ROOT))
    os.environ.update(env)
    from backend.auth import hash_password
    from backend.database import (create_project, create_server, create_user,
                                  get_project_servers, init_db, set_default_server)
    from backend.tokens import generate_token, hash_token
    from locotun_client import start_tunnel

    init_db()
    uid = create_user('Domain Owner', 'domains@test.invalid', 'domain-owner', hash_password('password123'))
    pid = create_project(uid, 'SMS', 'sms', '')
    token = generate_token()
    sid = create_server(pid, 'SMS origin', 'http://127.0.0.1:5015', hash_token(token))
    set_default_server(pid, sid)
    # A second project makes a wrong-project response distinguishable from a
    # successful proxy response and validates token/server isolation.
    other_pid = create_project(uid, 'Other', 'other', '')
    other_token = generate_token()
    other_sid = create_server(other_pid, 'Other origin', 'http://127.0.0.1:5015', hash_token(other_token))
    set_default_server(other_pid, other_sid)

    tunnel = start_tunnel(control_url='http://127.0.0.1:8015', token=token, local_url='http://127.0.0.1:5015')
    for _ in range(60):
        if tunnel.status == 'online':
            break
        time.sleep(.1)
    assert tunnel.status == 'online', tunnel.status
    print('PASS websocket bearer connection for shared server')

    client = httpx.Client(follow_redirects=False, timeout=10)
    path = '/domain-owner/sms/hello'
    for host, proto in (('one.example', 'https'), ('two.example', 'https'), ('one.example', 'http')):
        response = client.get('http://127.0.0.1:8015' + path, headers={
            'Host': host, 'X-Forwarded-Host': host, 'X-Forwarded-Proto': proto,
        })
        assert response.status_code == 200, (host, response.status_code, response.text)
        assert response.text == '/hello|' + host, response.text
        print(f'PASS {proto}://{host}{path} reaches the same server')

    redirect = client.get('http://127.0.0.1:8015/domain-owner/sms/redirect', headers={
        'Host': 'two.example', 'X-Forwarded-Host': 'two.example', 'X-Forwarded-Proto': 'https',
    })
    assert redirect.headers['location'] == '/domain-owner/sms/next'
    print('PASS proxy redirect retains incoming domain path namespace')

    assert len(get_project_servers(pid)) == 1
    assert client.get('http://127.0.0.1:8015/domain-owner/other/', headers={'Host': 'one.example'}).status_code == 503
    assert client.get('http://127.0.0.1:8015/domain-owner/missing/', headers={'Host': 'one.example'}).status_code == 404
    print('PASS no domain-specific server, cross-project isolation, and unknown-project rejection')

    assert client.get('http://127.0.0.1:8015/domain-owner/sms/', headers={'Host': 'evil.example'}).status_code == 400
    spoofed = client.get('http://127.0.0.1:8015/domain-owner/sms/', headers={
        'Host': 'one.example', 'X-Forwarded-Host': 'evil.example', 'X-Forwarded-Proto': 'https',
    })
    assert spoofed.status_code == 200 and spoofed.text == '/|one.example', spoofed.text
    print('PASS unverified hosts rejected and client-supplied forwarding host ignored')

    import websockets
    async def invalid_token_rejected():
        try:
            async with websockets.connect('ws://127.0.0.1:8015/tunnel/connect', additional_headers={'Authorization': 'Bearer invalid'}):
                return False
        except Exception:
            return True
    assert asyncio.run(invalid_token_rejected())
    print('PASS token isolation remains intact')
finally:
    if client:
        client.close()
    if tunnel:
        tunnel.shutdown()
    origin.shutdown()
    server.terminate()
    server.wait(timeout=10)
