import json, sqlite3
from backend.database import create_server, set_default_server
from backend.tokens import generate_token, hash_token
TOKEN=generate_token(); sid=create_server(2,'zero-arg-test','http://127.0.0.1:5000',hash_token(TOKEN)); set_default_server(2,sid)
open('token','w',encoding='utf-8').write(json.dumps({'control_url':'http://127.0.0.1:8000','token':TOKEN}))
print(sid,TOKEN)
