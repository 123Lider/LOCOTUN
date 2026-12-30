import os,sys,time,subprocess,threading,asyncio
from pathlib import Path
from http.server import BaseHTTPRequestHandler,HTTPServer
import httpx
root=Path(__file__).resolve().parent; db=root/'database'/'remaining-proxy-test.db'
if db.exists(): db.unlink()
env=os.environ.copy(); env.update({'DATABASE_PATH':'database/remaining-proxy-test.db','APP_PORT':'8012','BASE_URL':'http://127.0.0.1:8012','PUBLIC_BASE_URL':'http://127.0.0.1:8012','SECRET_KEY':'test-secret','MAX_REQUEST_BYTES':'10485760'})
class Origin(BaseHTTPRequestHandler):
 def do_GET(self):
  if self.path.startswith('/big-response'): self.send_response(200); self.end_headers(); self.wfile.write(b'x'*(11*1024*1024)); return
  if self.path.startswith('/app.js'): self.send_response(200); self.send_header('Content-Type','application/javascript'); self.end_headers(); self.wfile.write(b'fetch("/api/auth/login")'); return
  if self.path.startswith('/api/auth/login'): self.send_response(200); self.send_header('Content-Type','application/json'); self.end_headers(); self.wfile.write(b'{"authenticated":true}') ; return
  self.send_response(200); self.end_headers(); self.wfile.write(self.path.encode())
 def do_POST(self):
  n=int(self.headers.get('content-length','0')); b=self.rfile.read(n); self.send_response(200); self.end_headers(); self.wfile.write(b'body-ok')
 def log_message(self,*a): pass
origin=HTTPServer(('127.0.0.1',5012),Origin); threading.Thread(target=origin.serve_forever,daemon=True).start()
p=subprocess.Popen([sys.executable,'-m','uvicorn','backend.app:app','--host','127.0.0.1','--port','8012'],cwd=root,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
try:
 for _ in range(60):
  try:
   if httpx.get('http://127.0.0.1:8012/health',timeout=1).status_code==200: break
  except Exception: time.sleep(.2)
 os.environ.update(env); sys.path.insert(0,str(root))
 from backend.database import init_db,create_user,create_project,create_server,set_default_server
 from backend.auth import hash_password
 from backend.tokens import generate_token,hash_token
 init_db(); uid=create_user('Remaining Test','remain@test.invalid','remain-test',hash_password('password123')); pid=create_project(uid,'Remaining Project','remain-project',''); tok=generate_token(); sid=create_server(pid,'origin','http://127.0.0.1:5012',hash_token(tok)); set_default_server(pid,sid)
 from locotun_client import start_tunnel
 t=start_tunnel(control_url='http://127.0.0.1:8012',token=tok,local_url='http://127.0.0.1:5012')
 for _ in range(60):
  if t.status=='online': break
  time.sleep(.2)
 assert t.status=='online'; base='http://127.0.0.1:8012/remain-test/remain-project'; c=httpx.Client(timeout=20)
 # concurrent request matching
 def req(i):
  r=c.get(base+'/item/'+str(i)); return i,r.status_code,r.text
 from concurrent.futures import ThreadPoolExecutor
 with ThreadPoolExecutor(max_workers=20) as ex: results=list(ex.map(req,range(40)))
 assert all(i==int(body.split('/')[-1]) and code==200 for i,code,body in results); print('PASS concurrent request matching')
 # reconnect after client shutdown and restart
 t.shutdown(); time.sleep(.5); t=start_tunnel(control_url='http://127.0.0.1:8012',token=tok,local_url='http://127.0.0.1:5012')
 for _ in range(60):
  if t.status=='online': break
  time.sleep(.2)
 assert t.status=='online' and c.get(base+'/recovered').status_code==200; print('PASS reconnect recovery')
 # request limit
 r=c.post(base+'/oversize',content=b'x'*(11*1024*1024)); assert r.status_code==413; print('PASS oversized request rejection',r.status_code)
 # upstream response limit
 r=c.get(base+'/big-response'); assert r.status_code==502; print('PASS oversized response rejection',r.status_code)
 # JS rewrite and API path
 r=c.get(base+'/app.js'); assert b'/remain-test/remain-project/api/auth/login' in r.content; print('PASS javascript prefix rewrite')
 r=c.get(base+'/api/auth/login'); assert r.status_code==200 and r.json()['authenticated']; print('PASS public API login workflow')
 r=c.get('http://127.0.0.1:8012/login'); assert r.status_code==200; print('PASS direct localhost login unchanged')
 t.shutdown()
finally:
 origin.shutdown(); p.terminate(); p.wait(timeout=10)
