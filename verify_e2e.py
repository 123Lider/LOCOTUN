import re, time, threading
from http.server import BaseHTTPRequestHandler, HTTPServer
import httpx
from locotun_client import start_tunnel
BASE='http://127.0.0.1:8002'
class Origin(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200); self.send_header('Set-Cookie','a=1'); self.send_header('Set-Cookie','b=2'); self.end_headers(); self.wfile.write(('GET '+self.path).encode())
    def do_POST(self):
        body=self.rfile.read(int(self.headers.get('content-length','0'))); self.send_response(201); self.end_headers(); self.wfile.write(body)
    def log_message(self,*args): pass
origin=HTTPServer(('127.0.0.1',5004),Origin); threading.Thread(target=origin.serve_forever,daemon=True).start()
c=httpx.Client(follow_redirects=False)
def csrf(path):
 r=c.get(BASE+path); assert r.status_code==200; return re.search(r'name="csrf" value="([^"]+)',r.text).group(1)
unique=str(int(time.time()))
r=c.post(BASE+'/register',data={'name':'Verification User','username':'verify-'+unique,'email':'verify-'+unique+'@example.test','password':'correct-horse-battery','csrf':csrf('/register')}); assert r.status_code==303
r=c.post(BASE+'/projects/create',data={'name':'Verification Project','slug':'verify-project','description':'e2e','csrf':csrf('/dashboard')}); pid=re.search(r'/projects/(\d+)',r.headers['location']).group(1)
r=c.post(BASE+f'/projects/{pid}/servers/create',data={'name':'local','local_url':'http://127.0.0.1:5004','csrf':csrf(f'/projects/{pid}')}); assert r.status_code==303
r=c.get(BASE+r.headers['location']); token=re.search(r'<code id="token">([^<]+)',r.text).group(1)
tunnel=start_tunnel(control_url=BASE, token=token)
for _ in range(40):
 if tunnel.status=='online': break
 time.sleep(.25)
assert tunnel.status=='online', tunnel.status
url=BASE+'/verify-'+unique+'/verify-project/path?q=x'
r=c.get(url); assert r.status_code==200 and r.text=='GET /path?q=x', (r.status_code,r.text)
assert r.headers.get_list('set-cookie')==['a=1','b=2'],r.headers
r=c.post(url,content=b'payload'); assert r.status_code==201 and r.content==b'payload',(r.status_code,r.content)
tunnel.shutdown(); origin.shutdown(); print('E2E PASS', pid)
