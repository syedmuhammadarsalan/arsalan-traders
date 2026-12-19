"""Single-shop online trial. The local SQLite server stays private."""
import hashlib
import json
import os
import secrets
import sys
import time
from decimal import Decimal, DecimalException
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import server


class Row(dict):
    def __getitem__(self, key):
        if isinstance(key, int):
            return tuple(self.values())[key]
        return super().__getitem__(key)


def row_factory(cursor):
    names = [col.name for col in cursor.description or ()]
    # SUM(bigint) returns numeric. The shop stores integer paisa and packs.
    return lambda values: Row(zip(names, (int(v) if isinstance(v, Decimal) else v for v in values)))


class Store:
    def __init__(self, db):
        self.db = db

    def execute(self, sql, args=()):
        sql = sql.replace('?', '%s')
        if sql.startswith(('insert into docs(', 'insert into batches(')):
            cursor = self.db.execute(sql + ' returning id', args)
            return SimpleNamespace(lastrowid=cursor.fetchone()[0])
        return self.db.execute(sql, args)


def connect():
    import psycopg
    import certifi
    db = psycopg.connect(os.environ['DATABASE_URL'], sslmode='verify-full',
                         sslrootcert=certifi.where(), connect_timeout=8, row_factory=row_factory)
    return db


def session_key(token):
    return hashlib.sha256(token.encode()).hexdigest()


def dispatch(store, data, token, now):
    q = store.execute
    action = data['action']
    key = session_key(token)
    if action == 'logout':
        q('delete from sessions where sid=?', (key,))
        return {}, ''
    if action in ('login','recover'):
        q('delete from attempts where stamp<=?', (now-60,))
        q('delete from sessions where expires<=?', (now,))
        if q('select count(*) from attempts').fetchone()[0] >= 6:
            return {'error': 'Wait one minute before retrying'}, None
        user = q('select * from users where lower(name)=lower(?)',
                 (server.word(data['name']),)).fetchone()
        if action == 'recover':
            code = q('select digest from owner_codes where username=? and expires>?',
                     (user['name'] if user else '', now)).fetchone()
            if not code or not secrets.compare_digest(code[0], session_key(server.word(data['code']))):
                q('insert into attempts(stamp) values(?)', (now,))
                return {'error': 'Invalid or expired code'}, None
            salt = secrets.token_bytes(16)
            q('update users set salt=?,digest=? where name=?',
              (salt, server.password(data['password'], salt), user['name']))
            q('delete from owner_codes where username=?', (user['name'],))
            q('delete from sessions where username=?', (user['name'],))
            return {'changed': True}, ''
        digest = server.password(data['password'], user['salt'] if user and user['salt'] else bytes(16))
        if not user or not user['digest'] or not secrets.compare_digest(digest, user['digest']):
            q('insert into attempts(stamp) values(?)', (now,))
            return {'error': 'Invalid credentials'}, None
        q('delete from sessions where sid=?', (key,))
        token = secrets.token_urlsafe(32)
        q('insert into sessions(sid,username,expires) values(?,?,?)',
          (session_key(token), user['name'], now+28800))
        return {}, token
    who = q('select u.name,u.role from users u join sessions s on u.name=s.username '
            'where s.sid=? and s.expires>?', (key, now)).fetchone()
    if not who:
        return {'auth': 'login'}, ''
    if action == 'state':
        expiry = q('select expires from sessions where sid=?', (key,)).fetchone()[0]
        return dict(server.state(store, who), cloud=True, expires=expiry), None
    receipt = server.save(store, who, data)
    if os.getenv('PRIVATE_PRACTICE') == '1' and action not in ('Reset', 'Staff'):
        q('select public.snapshot_records()')
    if action == 'Reset':
        q('delete from sessions where username=?', (server.word(data['name']),))
    return {'receipt': receipt}, None


def run(data, token, agent=""):
    import psycopg
    try:
        with connect() as db:
            # Serialize this single shop's operations across function instances.
            db.execute("set local statement_timeout = '10s'")
            db.execute('select pg_advisory_xact_lock(812750)')
            if os.getenv('PRIVATE_PRACTICE') == '1' and os.getenv('SECURITY_V2') == '1':
                import safeguards
                return safeguards.dispatch(Store(db),data,token,int(time.time()),agent)
            return dispatch(Store(db), data, token, int(time.time()))
    except psycopg.IntegrityError:
        return {'error': 'Duplicate or invalid record. Check History.'}, None


class handler(BaseHTTPRequestHandler):
    def reply(self, data, token=None, status=200):
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Length', str(len(body)))
        if token is not None:
            age = data.get('cookieAge',28800) if token else 0
            self.send_header('Set-Cookie', f'__Host-shop={token}; Path=/; Max-Age={age}; Secure; HttpOnly; SameSite=Strict')
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        learning = os.getenv('ARSALAN_LEARNING') == '1' and os.getenv('PRIVATE_PRACTICE') != '1'
        origin = ('https://' + self.headers.get('Host', '')) if learning else os.getenv('APP_ORIGIN', '')
        if (not origin.startswith('https://') or origin != 'https://' + self.headers.get('Host','') or self.headers.get('Origin') != origin
                or self.headers.get('Content-Type') != 'application/json'):
            return self.reply({'error': 'Check the configured shop address.'}, status=403)
        try:
            length = int(self.headers.get('Content-Length', '0'))
            server.check(0 < length < 100000, 'Invalid request size')
            data = json.loads(self.rfile.read(length))
            if not isinstance(data,dict) or not (learning or isinstance(data.get('action'),str)):
                return self.reply({'error':'Invalid request'}, status=400)
            if learning:
                from learning import practice
                try:
                    return self.reply(practice(data))
                except ValueError as exc:
                    return self.reply({'error': str(exc)}, status=400)
            if os.getenv('PRIVATE_PRACTICE') != '1' and data.get('action')=='recover':
                return self.reply({'error':'Unavailable'},status=400)
            sid = SimpleCookie(self.headers.get('Cookie', '')).get('__Host-shop')
            result, token = run(data, sid.value if sid else '',self.headers.get('User-Agent',''))
        except (ValueError, TypeError, KeyError, DecimalException, OverflowError):
            return self.reply({'error': 'Check your entries and account permissions.'}, status=400)
        except Exception as exc:
            # Never log the connection string, submitted values or driver message.
            tags = ('certificate verify failed','password authentication failed',
                    'could not translate','timeout','permission denied','not found',
                    'could not load','invalid connection','not supported','refused',
                    'does not exist','ssl error','connection is bad')
            reason = next((tag for tag in tags if tag in str(exc).lower()), 'unknown')
            print('Service error',type(exc).__name__,getattr(exc,'sqlstate',None),reason,flush=True)
            return self.reply({'error': 'Service unavailable. Check History before retrying.'}, status=503)
        self.reply(result, token)
