"""Stateless learning exercise. Only fictional data belongs here."""
import sqlite3
from contextlib import closing
import server

WHO = ('Learner', 'owner')
SEED = [
    dict(action='Supplier', name='Example Supplier', phone=''),
    dict(action='Customer', name='Example Farmer', phone=''),
    dict(action='Product', name='Practice Pack', brand='Sample', category='Demo',
         pack='1 pack', barcode='', price=500, low=3),
    dict(action='Purchase', product=1, party=1, lot='DEMO-01', expiry='2099-01-01',
         qty=10, cost=320, paid=2000, note='Sample delivery', request='seed'),
]


def practice(data):
    history = data['history']
    server.check(isinstance(history, list) and len(history) <= 50, 'Reset practice to start again')
    with closing(sqlite3.connect(':memory:')) as db:
        db.row_factory = sqlite3.Row
        db.execute('pragma foreign_keys=on')
        db.executescript((server.ROOT / 'schema.sql').read_text())
        db.execute("insert into users(name,role) values('Learner','owner')")
        receipt = None
        for entry in SEED + history:
            server.check(isinstance(entry, dict) and entry.get('action') not in
                         ('Staff', 'Reset', 'login', 'setup', 'Backup'), 'Unavailable in practice')
            if entry.get('action') == 'Sale':
                server.check(isinstance(entry.get('items'), list) and len(entry['items']) <= 12,
                             'Use up to 12 lines per practice bill')
            receipt = server.save(db, WHO, entry)
        return dict(server.state(db, WHO), practice=True, receipt=receipt)
