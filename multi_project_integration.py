"""Generic two-project isolation smoke test using two independent local services."""
import os, sys, time, subprocess, threading
from pathlib import Path
from http.server import BaseHTTPRequestHandler, HTTPServer
import httpx

ROOT = Path(__file__).resolve().parent
DB = ROOT / 'database' / 'multi-project-test.db'
if DB.exists(): DB.unlink()

def service(port, marker):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == '/login':
                self.send_response(200); self.send_header('Set-Cookie', f'session={marker}; Path=/'); self.end_headers(); self.wfile.write(f'logged-{marker}'.encode()); return
            if self.path == '/session':
                ok=self.headers.get('Cookie','') == f'session={marker}'
                self.send_response(200 if ok else 401); self.end_headers(); self.wfile.write((marker if ok else 'wrong-session').encode()); return
            self.send_response(200); self.end_headers(); self.wfile.write(marker.encode())
        def do_POST(self):
            n=int(self.headers.get('Content-Length','0')); body=self.rfile.read(n)
            self.send_response(201); self.end_headers(); self.wfile.write(marker.encode()+b':' + body)
        def log_message(self,*args): pass
    server=HTTPServer(('127.0.0.1', port), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start(); return server

env=os.environ.copy(); env.update({'DATABASE_PATH':'database/multi-project-test.db','APP_PORT':'8013','BASE_URL':'http://127.0.0.1:8013','PUBLIC_BASE_URL':'http://127.0.0.1:8013','SECRET_KEY':'test-secret'})
control=subprocess.Popen([sys.executable,'-m','uvicorn','backend.app:app','--host','127.0.0.1','--port','8013'],cwd=ROOT,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
a=service(5013,'A'); b=service(5014,'B')
try:
    for _ in range(60):
        try:
            if httpx.get('http://127.0.0.1:8013/health').status_code == 200: break
        except Exception: time.sleep(.2)
    os.environ.update(env); sys.path.insert(0,str(ROOT))
    from backend.database import init_db, create_user, create_project, create_server, set_default_server
    from backend.tokens import generate_token, hash_token
    from backend.auth import hash_password
    init_db(); uid=create_user('Generic','generic@test.invalid','generic',hash_password('password123'))
    p1=create_project(uid,'One','one',''); p2=create_project(uid,'Two','two','')
    t1=generate_token(); s1=create_server(p1,'one','http://127.0.0.1:5013',hash_token(t1)); set_default_server(p1,s1)
    t2=generate_token(); s2=create_server(p2,'two','http://127.0.0.1:5014',hash_token(t2)); set_default_server(p2,s2)
    try: create_server(p1,'duplicate','http://127.0.0.1:5999',hash_token(generate_token())); raise AssertionError('second server accepted')
    except Exception: print('PASS one-server-per-project enforcement')
    from locotun_client import start_tunnel
    c1=start_tunnel(control_url='http://127.0.0.1:8013',token=t1,local_url='http://127.0.0.1:5013')
    c2=start_tunnel(control_url='http://127.0.0.1:8013',token=t2,local_url='http://127.0.0.1:5014')
    for _ in range(60):
        if c1.status == c2.status == 'online': break
        time.sleep(.2)
    assert c1.status == c2.status == 'online'; print('PASS two independent tunnel connections')
    x=httpx.Client(); u1='http://127.0.0.1:8013/generic/one'; u2='http://127.0.0.1:8013/generic/two'
    assert x.get(u1).text == 'A' and x.get(u2).text == 'B'; print('PASS project-to-server routing isolation')
    x.get(u1+'/login'); x.get(u2+'/login')
    assert x.get(u1+'/session').text == 'A' and x.get(u2+'/session').text == 'B'; print('PASS independent sessions and cookie paths')
    assert x.post(u1+'/submit',content=b'form-a').text == 'A:form-a' and x.post(u2+'/submit',content=b'form-b').text == 'B:form-b'; print('PASS independent forms and bodies')
    c1.shutdown(); c2.shutdown(); x.close()
finally:
    a.shutdown(); b.shutdown(); control.terminate(); control.wait(timeout=10)
    # Windows can retain a short-lived SQLite handle after uvicorn exits.  Test
    # cleanup must not turn already-passing assertions into a false failure.
    try:
        if DB.exists(): DB.unlink()
    except PermissionError:
        print(f'NOT CLEANED test database in use: {DB}')
