import tempfile
import json
import sqlite3
from pathlib import Path
import unittest
from api import shop
import server
from learning import practice
from recover_records import TABLES,restore


class Private(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        self.db.row_factory=sqlite3.Row
        self.db.executescript(Path('schema.sql').read_text()+"""
        create table sessions(sid text, username text, expires integer);
        create table attempts(stamp integer);
        create table owner_codes(username text,digest text,expires integer);
        insert into users(name,role) values('A','owner'),('B','owner');
        """)
        self.key=shop.secrets.token_urlsafe(20)
        self.data=dict(action='recover',name='A',code=self.key,password=shop.secrets.token_urlsafe(20))
        self.db.execute("insert into owner_codes values('A',?,500)",(shop.session_key(self.key),))

    def call(self,now=100,**kwargs):
        return shop.dispatch(self.db,{**self.data,**kwargs},'',now)

    def test_activation(self):
        self.assertIn('error',self.call(action='login')[0])
        self.assertIn('error',self.call(name='B')[0])
        self.assertIn('error',self.call(now=501)[0])
        self.db.execute("insert into sessions values('old','A',1000)")
        self.assertTrue(self.call()[0]['changed'])
        self.assertFalse(self.db.execute('select * from sessions').fetchall())
        self.assertIn('error',self.call()[0])
        self.assertTrue(self.call(action='login')[1])

    def test_throttle(self):
        for _ in range(6):
            self.assertIn('error',self.call(code='wrong')[0])
        self.assertIn('Wait',self.call()[0]['error'])
        self.assertTrue(self.call(now=161)[0]['changed'])

    def test_restore(self):
        sale=dict(action='Sale',items=[dict(batch=1,qty=2,price=50000)],party=2,
                  paid=100,discount=0,request='test')
        sample=practice({'history':[sale]})
        with tempfile.TemporaryDirectory() as d:
            src=Path(d)/'test.json'
            dest=Path(d)/'review.sqlite'
            src.write_text(json.dumps({t:sample[t] for t in TABLES}))
            restore(src,dest)
            with self.assertRaises(FileExistsError):restore(src,dest)
            db=sqlite3.connect(dest)
            self.assertEqual(db.execute('select qty from batches').fetchone()[0],8)
            self.assertEqual(db.execute('select total-paid from docs where party=2').fetchone()[0],90000)
            db.close()
