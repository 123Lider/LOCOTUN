import os, sys, time, threading
from pathlib import Path
from http.server import BaseHTTPRequestHandler, HTTPServer
ROOT=Path(__file__).resolve().parent
LOG=ROOT/'browser-request-log.txt'; LOG.write_text('')
class App(BaseHTTPRequestHandler):
 def do_GET(self):
  with LOG.open('a') as f:f.write('GET '+self.path+'\n')
  if self.path=='/': body=b'''<html><head><script src="/assets/app.js"></script></head><body>ready</body></html>'''; ct='text/html'
  elif self.path=='/assets/app.js': body=b'''fetch("/api/csrf-token").then(r=>r.text()).then(()=>fetch("/api/files?path=")).then(r=>r.text()).then(x=>document.body.setAttribute("data-result",x));''';ct='application/javascript'
  elif self.path=='/api/csrf-token': body=b'csrf-ok';ct='text/plain'
  elif self.path.startswith('/api/files?'): body=b'files-ok';ct='text/plain'
  else: self.send_error(404);return
  self.send_response(200);self.send_header('Content-Type',ct);self.end_headers();self.wfile.write(body)
 def log_message(self,*a):pass
origin=HTTPServer(('127.0.0.1',5020),App);threading.Thread(target=origin.serve_forever,daemon=True).start()
env=os.environ.copy();env.update({'DATABASE_PATH':'database/browser-subpath.db','BASE_URL':'http://127.0.0.1:8020','PUBLIC_BASE_URL':'http://127.0.0.1:8020','SECRET_KEY':'test-secret'})
import subprocess
p=subprocess.Popen([sys.executable,'-m','uvicorn','backend.app:app','--host','127.0.0.1','--port','8020'],cwd=ROOT,env=env)
for _ in range(50):
 try:
  import httpx
  if httpx.get('http://127.0.0.1:8020/health').status_code==200:break
 except:time.sleep(.1)
os.environ.update(env)
from backend.database import init_db,create_user,create_project,create_server,set_default_server
from backend.tokens import generate_token,hash_token
init_db(); uid=create_user('Browser','browser@test','browser', 'x'); pid=create_project(uid,'Browser App','browser-app','');token=generate_token();sid=create_server(pid,'app','http://127.0.0.1:5020',hash_token(token));set_default_server(pid,sid)
from locotun_client import start_tunnel
t=start_tunnel(control_url='http://127.0.0.1:8020',token=token,local_url='http://127.0.0.1:5020')
while t.status!='online':time.sleep(.1)
print('READY',flush=True)
try:
 while True:time.sleep(1)
finally:t.shutdown();p.terminate();origin.shutdown()
