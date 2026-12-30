"""Exercise dynamic public origins and Host/proxy rejection via a live LOCOTUN server."""
import os, re, sys, time, subprocess
from pathlib import Path
import httpx

ROOT=Path(__file__).resolve().parent
DB=ROOT/'database'/'origin-host-test.db'
for p in (DB, DB.with_suffix('.db-wal'), DB.with_suffix('.db-shm')):
    try: p.unlink()
    except FileNotFoundError: pass
env=os.environ.copy(); env.update({
 'DATABASE_PATH':'database/origin-host-test.db','APP_PORT':'8014','BASE_URL':'http://127.0.0.1:8014',
 'SECRET_KEY':'test-secret','TRUSTED_HOSTS':'127.0.0.1,localhost,example.com',
 'TRUSTED_PROXIES':'127.0.0.1/32',
})
server=subprocess.Popen([sys.executable,'-m','uvicorn','backend.app:app','--host','127.0.0.1','--port','8014'],cwd=ROOT,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
def csrf(client, host, path):
    r=client.get('http://127.0.0.1:8014'+path,headers={'Host':host}); assert r.status_code==200, r.status_code
    return re.search(r'name="csrf" value="([^"]+)',r.text).group(1)
try:
 for _ in range(50):
  try:
   if httpx.get('http://127.0.0.1:8014/health').status_code==200: break
  except httpx.HTTPError: time.sleep(.1)
 c=httpx.Client(follow_redirects=False)
 # Real control-panel flow on localhost, then project creation and rendered URL.
 token=csrf(c,'localhost:8000','/register')
 r=c.post('http://127.0.0.1:8014/register',headers={'Host':'localhost:8000'},data={'name':'Origin Test','email':'origin@test.invalid','password':'password123','csrf':token}); assert r.status_code==303
 token=csrf(c,'localhost:8000','/dashboard')
 r=c.post('http://127.0.0.1:8014/projects/create',headers={'Host':'localhost:8000'},data={'name':'Origin Project','description':'','csrf':token}); pid=re.search(r'/projects/(\d+)',r.headers['location']).group(1)
 r=c.get(f'http://127.0.0.1:8014/projects/{pid}',headers={'Host':'localhost:8000'}); assert 'http://localhost:8000/origin-test/origin-project' in r.text; print('PASS localhost dynamic project URL')
 r=c.get(f'http://127.0.0.1:8014/projects/{pid}',headers={'Host':'127.0.0.1:8000'}); assert 'http://127.0.0.1:8000/origin-test/origin-project' in r.text; print('PASS loopback dynamic project URL')
 r=c.get(f'http://127.0.0.1:8014/projects/{pid}',headers={'Host':'example.com','X-Forwarded-Host':'example.com','X-Forwarded-Proto':'https'}); assert 'https://example.com/origin-test/origin-project' in r.text; print('PASS trusted proxy custom-domain URL')
 r=c.get('http://127.0.0.1:8014/register',headers={'Host':'evil.example'}); assert r.status_code==400; print('PASS invalid host rejected')
 import socket
 # httpx normalizes an authority containing user-info before it reaches the
 # server. Send the wire representation directly so this checks the actual
 # ASGI/proxy boundary instead of the HTTP client's URL parser.
 with socket.create_connection(('127.0.0.1', 8014), timeout=5) as raw:
  raw.sendall(b'GET /register HTTP/1.1\r\nHost: localhost:8000@evil.example\r\nConnection: close\r\n\r\n')
  response=b''
  while True:
   chunk=raw.recv(4096)
   if not chunk: break
   response += chunk
 assert b' 400 ' in response.split(b'\r\n',1)[0], response.split(b'\r\n',1)[0]
 print('PASS host injection rejected')
finally:
 server.terminate(); server.wait(timeout=10)
 c.close()
