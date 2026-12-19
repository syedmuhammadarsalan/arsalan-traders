"""Run privately once against an empty test database."""
from getpass import getpass
from pathlib import Path
from api.shop import connect, Store, server


def schema():
    sql = Path(__file__).with_name('schema.sql').read_text()
    return (sql.replace('id INTEGER PRIMARY KEY', 'id BIGSERIAL PRIMARY KEY')
            .replace('INTEGER', 'BIGINT').replace('BLOB', 'BYTEA')
            .replace(' COLLATE NOCASE', '') + """
CREATE UNIQUE INDEX IF NOT EXISTS user_names ON users(lower(name));
CREATE UNIQUE INDEX IF NOT EXISTS party_names ON parties(kind,lower(name),phone);
CREATE TABLE IF NOT EXISTS sessions(sid TEXT PRIMARY KEY,username TEXT REFERENCES users,expires BIGINT NOT NULL);
CREATE TABLE IF NOT EXISTS attempts(stamp BIGINT NOT NULL);
""")


if __name__ == '__main__':
    name = input('Owner username: ')
    password = getpass('Owner password (typing is hidden): ')
    server.check(password == getpass('Repeat password: '), 'Passwords differ')
    with connect() as db:
        db.execute('select pg_advisory_xact_lock(812750)')
        for statement in schema().split(';'):
            if statement.strip():
                db.execute(statement)
        server.check(not db.execute('select 1 from users').fetchone(), 'Already configured')
        server.add_user(Store(db), dict(name=name, password=password), 'owner')
    print('Trial owner created.')
