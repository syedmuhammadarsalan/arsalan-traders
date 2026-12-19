"""Restore a practice JSON backup to a NEW offline database for reconciliation."""
import json
import sqlite3
import sys
from pathlib import Path

TABLES = ['products','parties','batches','docs','lines','moves','sale_returns']


def restore(source, destination):
    data = json.loads(Path(source).read_text(encoding='utf8'))
    if set(data) != set(TABLES):
        raise ValueError('Unexpected backup format')
    path = Path(destination)
    path.touch(mode=0o600, exist_ok=False)
    db = sqlite3.connect(path)
    try:
        db.execute('pragma foreign_keys=on')
        db.executescript(Path(__file__).with_name('schema.sql').read_text())
        with db:
            names = {r['staff'] for t in ['docs','moves'] for r in (data[t] or []) if r['staff']}
            for name in names:
                db.execute("insert into users(name,role) values(?,'disabled')", (name,))
            for t in TABLES:
                columns = [r[1] for r in db.execute('pragma table_info('+t+')')]
                for row in data[t] or []:
                    if set(row) != set(columns):
                        raise ValueError('Invalid fields in '+t)
                    db.execute('insert into '+t+' values('+','.join('?' for _ in columns)+')',
                               [row[k] for k in columns])
            if db.execute('pragma integrity_check').fetchone()[0]!='ok' or db.execute('pragma foreign_key_check').fetchall():
                raise ValueError('Bad backup')
    except Exception:
        db.close()
        path.unlink()
        raise
    finally:
        db.close()


if __name__ == '__main__':
    restore(sys.argv[1],sys.argv[2])
    print('Restored an offline review copy. No passwords or active accounts were restored.')
