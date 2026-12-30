import re, httpx, sys
base='http://127.0.0.1:8000'
c=httpx.Client(follow_redirects=False)
def csrf(url):
 r=c.get(base+url); assert r.status_code==200,(url,r.status_code,r.text[:200]); return re.search(r'name="csrf" value="([^"]+)',r.text).group(1)
r=c.post(base+'/register',data={'name':'Integration User','username':'integration-user','email':'integration@example.test','password':'correct-horse-battery','csrf':csrf('/register')}); assert r.status_code==303,r.text
r=c.post(base+'/projects/create',data={'name':'Integration Project','slug':'integration-project','description':'e2e','csrf':csrf('/dashboard')}); assert r.status_code==303,r.text
pid=re.search(r'/projects/(\d+)',r.headers['location']).group(1)
r=c.post(base+f'/projects/{pid}/servers/create',data={'name':'local','local_url':'http://127.0.0.1:5000','csrf':csrf(f'/projects/{pid}')}); assert r.status_code==303,r.text
token=httpx.URL(r.headers['location']).params['new_token']
print(pid,token)
