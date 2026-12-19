"""Exercise online dispatch locally and optionally in a temporary PostgreSQL schema."""
import os
import sqlite3
import unittest
import uuid
from pathlib import Path
import cloud_init
from api import shop


class Trial(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(Path(__file__).with_name('schema.sql').read_text())
        self.db.executescript('CREATE TABLE sessions' + cloud_init.schema().split('CREATE TABLE IF NOT EXISTS sessions')[1])
        self.start()

    def start(self):
        self.login = dict(name='Trial', password='example-only-123')
        shop.server.add_user(self.db, self.login, 'owner')
        self.token = self.call('login', **self.login)[1]

    def call(self, action, token=None, now=100, **fields):
        return shop.dispatch(self.db, dict(action=action, request=str(uuid.uuid4()), **fields),
                             token if token is not None else getattr(self, 'token', ''), now)

    def test_session(self):
        self.assertTrue(self.call('state')[0]['cloud'])
        self.assertEqual(self.call('setup', token='')[0], {'auth':'login'})
        self.assertEqual(self.call('state', now=28900)[0], {'auth':'login'})
        self.call('logout')
        self.assertEqual(self.call('state')[0], {'auth':'login'})

    def test_staff(self):
        staff = dict(name='Cashier', password='example-test-456')
        self.call('Staff', **staff)
        token = self.call('login', token='', **staff)[1]
        self.assertFalse(self.call('state', token)[0]['owner'])
        with self.assertRaises(ValueError):
            self.call('Supplier', token, name='Test', phone='')
        self.call('Reset', name='Cashier', password='changed-test-456')
        self.assertEqual(self.call('state', token)[0], {'auth':'login'})

    def test_stock(self):
        self.call('Product', name='Test', pack='Box', price=500, low=1, brand='', barcode='', category='Trial')
        self.call('Opening stock', product=1, qty=2, lot='A', expiry='2099-01-01', cost=300, note='')
        self.call('Customer', name='Farmer', phone='')
        self.call('Sale', items=[dict(batch=1,qty=1,price=50000)], discount=0, paid=0, party=1)
        self.call('Received', party=1, amount=200)
        state = self.call('state')[0]
        self.assertEqual(state['batches'][0]['qty'], 1)
        self.assertEqual(sum(d['total']-d['paid'] for d in state['docs'] if d['party']),30000)


@unittest.skipUnless(os.getenv('TEST_DATABASE_URL'), 'Dedicated PostgreSQL test URL missing')
class PostgresTrial(Trial):
    def setUp(self):
        from unittest.mock import patch
        with patch.dict(os.environ, DATABASE_URL=os.environ['TEST_DATABASE_URL']):
            db = shop.connect()
        self.addCleanup(db.close)
        self.addCleanup(db.rollback)
        namespace = 'trial_' + uuid.uuid4().hex
        db.execute('create schema ' + namespace)
        db.execute('set local search_path to ' + namespace)
        for sql in cloud_init.schema().split(';'):
            if sql.strip():
                db.execute(sql)
        self.db = shop.Store(db)
        self.start()
