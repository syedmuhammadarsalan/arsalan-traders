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
    db = psycopg.connect(os.environ['DATABASE_URL'], sslmode='verify-full',
                         sslrootcert='system', connect_timeout=8, row_factory=row_factory)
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
    if action == 'login':
        q('delete from attempts where stamp<=?', (now-60,))
        q('delete from sessions where expires<=?', (now,))
        if q('select count(*) from attempts').fetchone()[0] >= 6:
            return {'error': 'Wait one minute before retrying'}, None
        user = q('select * from users where lower(name)=lower(?)',
                 (server.word(data['name']),)).fetchone()
        digest = server.password(data['password'], user['salt'] if user else bytes(16))
        if not user or not secrets.compare_digest(digest, user['digest']):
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
        return dict(server.state(store, who), cloud=True), None
    receipt = server.save(store, who, data)
    if action == 'Reset':
        q('delete from sessions where username=?', (server.word(data['name']),))
    return {'receipt': receipt}, None


def run(data, token):
    import psycopg
    try:
        with connect() as db:
            # Serialize this single shop's operations across function instances.
            db.execute("set local statement_timeout = '10s'")
            db.execute('select pg_advisory_xact_lock(812750)')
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
            age = 28800 if token else 0
            self.send_header('Set-Cookie', f'__Host-shop={token}; Path=/; Max-Age={age}; Secure; HttpOnly; SameSite=Strict')
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        learning = os.getenv('ARSALAN_LEARNING') == '1'
        origin = ('https://' + self.headers.get('Host', '')) if learning else os.getenv('APP_ORIGIN', '')
        if (not origin.startswith('https://') or self.headers.get('Origin') != origin
                or self.headers.get('Content-Type') != 'application/json'):
            return self.reply({'error': 'Check the configured shop address.'}, status=403)
        try:
            length = int(self.headers.get('Content-Length', '0'))
            server.check(0 < length < 100000, 'Invalid request size')
            data = json.loads(self.rfile.read(length))
            if learning:
                from learning import practice
                try:
                    return self.reply(practice(data))
                except ValueError as exc:
                    return self.reply({'error': str(exc)}, status=400)
            sid = SimpleCookie(self.headers.get('Cookie', '')).get('__Host-shop')
            result, token = run(data, sid.value if sid else '')
        except (ValueError, TypeError, KeyError, DecimalException, OverflowError):
            return self.reply({'error': 'Check your entries and account permissions.'}, status=400)
        except Exception:
            return self.reply({'error': 'Service unavailable. Check History before retrying.'}, status=503)
        self.reply(result, token)
