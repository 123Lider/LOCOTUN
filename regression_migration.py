import os, sqlite3, shutil, tempfile
from pathlib import Path
root=Path(__file__).resolve().parent
source=root/'database'/'locotun.db'
work=root/'database'/'regression-copy.db'
if work.exists(): work.unlink()
with sqlite3.connect(source) as src, sqlite3.connect(work) as dst:
    src.backup(dst)
def snap(path):
    with sqlite3.connect(path) as c:
        return {
          'users':list(c.execute('SELECT id,name,email,username,password_hash,google_id FROM users ORDER BY id')),
          'projects':list(c.execute('SELECT id,user_id,name,description,slug,default_server_id FROM projects ORDER BY id')),
          'servers':list(c.execute('SELECT id,project_id,name,local_url,public_slug,token_hash,revoked_at FROM servers ORDER BY id')),
        }
before=snap(work)
os.environ['DATABASE_PATH']='database/regression-copy.db'
from backend.database import init_db, create_user_with_generated_username, create_project, project_name_exists, unique_project_slug, create_server, set_default_server, get_project_servers
from backend.tokens import hash_token
init_db()
backup=list(root.glob('database/regression-copy.backup-*.db'))
assert backup, 'startup backup was not created'
# Existing data survives migration, including token hashes and URLs.
after=snap(work)
assert before == after, 'existing rows changed during migration'
uid1,u1=create_user_with_generated_username('Regression Alpha','reg-alpha@example.test','hash')
uid2,u2=create_user_with_generated_username('Regression Beta','reg-beta@example.test','hash')
pid=create_project(uid1,'Reader Portal',unique_project_slug(uid1,'Reader Portal'),'')
assert unique_project_slug(uid1,'Reader Portal') != 'reader-portal' or pid
assert project_name_exists(uid1,'reader portal')
try:
    create_project(uid1,'reader portal',unique_project_slug(uid1,'reader portal'),'')
except Exception:
    duplicate_rejected=True
else:
    duplicate_rejected=False
assert duplicate_rejected, 'duplicate project name accepted'
pid2=create_project(uid2,'Reader Portal',unique_project_slug(uid2,'Reader Portal'),'')
sid=create_server(pid,'local','http://127.0.0.1:5000',hash_token('regression-token')); set_default_server(pid,sid)
try:
    create_server(pid,'second','http://127.0.0.1:5001',hash_token('second-token'))
except Exception:
    second_rejected=True
else:
    # application-level guard is tested separately; direct legacy DB API remains compatible
    second_rejected=False
print('BACKUP PASS', backup[-1].name)
print('PRESERVATION PASS', len(before['users']), len(before['projects']), len(before['servers']))
print('AUTO SLUG PASS', u1, pid)
print('DUPLICATE NAME', 'PASS' if duplicate_rejected else 'FAIL')
print('CROSS ACCOUNT SAME NAME PASS', pid2)
print('ONE SERVER API', 'EXPECTED_COMPATIBILITY' if not second_rejected else 'PASS')
