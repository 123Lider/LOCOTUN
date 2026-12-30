import os,sys,time,subprocess,threading,base64,json,asyncio
from pathlib import Path
from http.server import BaseHTTPRequestHandler,HTTPServer
import httpx
root=Path(__file__).resolve().parent; db=root/'database'/'live-proxy-test.db'
if db.exists(): db.unlink()
env=os.environ.copy(); env.update({'DATABASE_PATH':'database/live-proxy-test.db','APP_PORT':'8011','BASE_URL':'http://127.0.0.1:8011','PUBLIC_BASE_URL':'http://127.0.0.1:8011','SECRET_KEY':'test-secret'})
p=subprocess.Popen([sys.executable,'-m','uvicorn','backend.app:app','--host','127.0.0.1','--port','8011'],cwd=root,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
class Origin(BaseHTTPRequestHandler):
 def do_any(self):
  n=int(self.headers.get('content-length','0')); body=self.rfile.read(n); path=self.path
  if path=='/redirect': self.send_response(302); self.send_header('Location','/static/app.js'); self.end_headers(); return
  if path=='/page': self.send_response(200); self.send_header('Content-Type','text/html'); self.send_header('Set-Cookie','a=1; Path=/'); self.send_header('Set-Cookie','b=2; Path=/'); self.end_headers(); self.wfile.write(b'<html><link href="/static/app.css"><script src="/static/app.js"></script><script>fetch("/api/auth/login")</script></html>'); return
  if path=='/static/app.css': self.send_response(200); self.send_header('Content-Type','text/css'); self.end_headers(); self.wfile.write(b'body{background:url(/static/x.png)}'); return
  if path=='/static/app.js': self.send_response(200); self.send_header('Content-Type','application/javascript'); self.end_headers(); self.wfile.write(b'fetch("/api/auth/login")'); return
  self.send_response(204 if self.command=='OPTIONS' else (200 if self.command in ('GET','HEAD') else 201)); self.send_header('Content-Type','text/plain'); self.end_headers();
  if self.command!='HEAD': self.wfile.write((self.command+' '+path+' '+body.decode()).encode())
 def do_GET(self): self.do_any()
 def do_POST(self): self.do_any()
 def do_PUT(self): self.do_any()
 def do_PATCH(self): self.do_any()
 def do_DELETE(self): self.do_any()
 def do_OPTIONS(self): self.do_any()
 def do_HEAD(self): self.do_any()
 def log_message(self,*a): pass
origin=HTTPServer(('127.0.0.1',5011),Origin); threading.Thread(target=origin.serve_forever,daemon=True).start()
try:
 for _ in range(50):
  try:
   if httpx.get('http://127.0.0.1:8011/health',timeout=1).status_code==200: break
  except Exception: time.sleep(.2)
 sys.path.insert(0,str(root)); os.environ.update(env)
 from backend.database import init_db,create_user,create_project,create_server,set_default_server
 from backend.auth import hash_password
 from backend.tokens import generate_token,hash_token
 from backend.database import get_user_by_email
 init_db(); uid=create_user('Live Test','live@test.invalid','live-test',hash_password('password123')); pid=create_project(uid,'Live Project','live-project',''); tok=generate_token(); sid=create_server(pid,'origin','http://127.0.0.1:5011',hash_token(tok)); set_default_server(pid,sid)
 from locotun_client import start_tunnel
 t=start_tunnel(control_url='http://127.0.0.1:8011',token=tok,local_url='http://127.0.0.1:5011')
 for _ in range(50):
  if t.status=='online': break
  time.sleep(.2)
 assert t.status=='online',t.status; print('PASS websocket bearer connection')
 c=httpx.Client(follow_redirects=False,timeout=10); base='http://127.0.0.1:8011/live-test/live-project'
 for m in ['GET','POST','PUT','PATCH','DELETE','OPTIONS','HEAD']:
  r=c.request(m,base+'/echo?q=1',content=b'body' if m not in ('GET','HEAD','OPTIONS') else None); assert r.status_code in (200,201,204), (m,r.status_code); print('PASS',m)
 r=c.get(base+'/page'); assert b'/live-test/live-project/static/app.js' in r.content and len(r.headers.get_list('set-cookie'))==2; print('PASS html rewrite and cookies')
 r=c.get(base+'/static/app.css'); assert b'/live-test/live-project/static/x.png' in r.content; print('PASS css rewrite')
 r=c.get(base+'/redirect'); assert r.headers['location'].startswith('/live-test/live-project/'); print('PASS redirect rewrite')
 import websockets
 async def bad_ws():
  try:
   async with websockets.connect('ws://127.0.0.1:8011/tunnel/connect',additional_headers={'Authorization':'Bearer invalid'}):
    return False
  except Exception:
   return True
 assert asyncio.run(bad_ws()); print('PASS invalid bearer rejection')
 t.shutdown(); print('PASS graceful disconnect')
finally:
 origin.shutdown(); p.terminate(); p.wait(timeout=10)
