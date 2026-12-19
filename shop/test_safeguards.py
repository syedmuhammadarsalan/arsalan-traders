"""Run with python -m unittest test_safeguards after installing pgserver and requirements."""
import os
import json
import tempfile, socket, subprocess
import unittest
from pathlib import Path
from unittest.mock import patch
import secrets
import uuid
import importlib.util

@unittest.skipUnless(importlib.util.find_spec('pgserver'), 'Optional local PostgreSQL fixture needs pgserver')
class Protected(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import pgserver, psycopg, cloud_init, safeguards
        from api import shop
        cls.sec=safeguards
        cls.shop=shop
        temp=tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        binaries=Path(pgserver.__file__).parent/'pginstall'/'bin'
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',0))
            port=sock.getsockname()[1]
        data=Path(temp.name)/'db'
        pw=secrets.token_hex(24)
        pwfile=Path(temp.name)/'password'
        pwfile.write_text(pw)
        subprocess.run([binaries/'initdb','-D',data,'-U','postgres','-A','scram-sha-256','--pwfile',pwfile],check=True,stdout=subprocess.DEVNULL)
        cmd=[binaries/'pg_ctl','-D',data]
        subprocess.run(cmd+['-l',str(Path(temp.name)/'log'),'-o',f"-h 127.0.0.1 -p {port} -k ''",'start'],check=True)
        cls.addClassCleanup(subprocess.run,cmd+['stop'])
        cls.connection_args=dict(host='127.0.0.1',port=port,user='postgres',dbname='postgres',password=pw)
        cls.db=psycopg.connect(host='127.0.0.1',port=port,user='postgres',dbname='postgres',password=pw,row_factory=shop.row_factory)
        cls.addClassCleanup(cls.db.close)
        cls.db.execute('create role practice_web')
        cls.db.execute(cloud_init.schema())
        cls.db.execute(Path('private.sql').read_text())
        cls.db.execute(Path('security.sql').read_text())
        cls.db.execute(Path('trusted.sql').read_text())
        cls.db.execute('set role practice_web')
        cls.db.commit()
        env=patch.dict(os.environ,PRACTICE_MFA_KEY=safeguards.Fernet.generate_key().decode())
        env.start()
        cls.addClassCleanup(env.stop)

    def setUp(self):
        self.addCleanup(self.db.rollback)
        self.now=1900000000
        self.pw=secrets.token_hex(14)
        self.store=self.shop.Store(self.db)
        self.owner='arsalan'
        self.token=''
        for who in ('arsalan','father'):
            salt=secrets.token_bytes(16)
            self.db.execute('update users set salt=%s,digest=%s where name=%s',(salt,self.sec.server.password(self.pw,salt),who))
        self.token=self.login()[1]

    def call(self,action,token=None,**data):
        data.setdefault('request',str(uuid.uuid4()))
        with self.db.transaction():
            return self.sec.dispatch(self.store,dict(data,action=action),self.token if token is None else token,self.now,'Android Chrome')

    def login(self,name='arsalan',otp='',password=None):
        return self.call('login',token='',name=name,password=password or self.pw,otp=otp)

    def test_factor(self):
        old=self.login()[1]
        setup=self.call('Begin2FA',current=self.pw)[0]
        code=self.sec.pyotp.TOTP(setup['secret'])
        key=self.call('Confirm2FA',otp=code.at(self.now))[0]['rescue']
        self.assertEqual(self.call('state',old)[0]['auth'],'login')
        self.assertIsNone(self.login()[1])
        self.assertIsNone(self.login(otp=code.at(self.now))[1])
        self.now+=30
        second=self.login(otp=code.at(self.now))[1]
        self.assertTrue(second)
        recovered=self.login(otp=key)[1]
        self.assertTrue(recovered)
        self.assertFalse(self.call('state',recovered)[0]['mfa'])
        self.assertEqual(self.call('state',second)[0]['auth'],'login')
        log=json.dumps(self.call('Audit',recovered)[0])
        for secret in (self.pw,key,setup['secret'],second):
            self.assertNotIn(secret,log)

    def test_throttle_device_expiry(self):
        for i in range(6):self.login(password='invalid')
        self.assertIn('wait',self.login()[0]['error'])
        self.assertTrue(self.login('father')[1])
        self.now+=61
        other=self.login()[1]
        devices=self.call('Devices')[0]['devices']
        target=next(x for x in devices if not x['current'])
        self.assertNotIn('sid',target)
        self.call('Revoke',id=target['device_id'])
        self.assertEqual(self.call('state',other)[0]['auth'],'login')
        self.now+=1800
        self.assertEqual(self.call('state')[0]['auth'],'login')

    def test_sales(self):
        self.call('Product',name='Pack',brand='',category='demo',pack='Unit',price=500,barcode='',low=2)
        product=self.call('state')[0]['products'][0]['id']
        self.call('Opening stock',product=product,lot='L',qty=3,cost=350,note='',expiry='2099-01-01')
        batch=self.call('state')[0]['batches'][0]['id']
        sale=dict(request='once',items=[dict(batch=batch,qty=2,price=50000)],discount=0,paid=1000)
        first=self.call('Sale',**sale)[0]
        self.assertEqual(first['receipt'],self.call('Sale',**sale)[0]['receipt'])
        with self.assertRaises(ValueError): self.call('Sale',**dict(sale,paid=300))
        with self.assertRaises(ValueError): self.call('Sale',**dict(sale,request='twice'))
        self.assertEqual(self.call('BackupRead')[0]['records']['batches'][0]['qty'],1)
        self.assertEqual(len([r for r in self.call('Audit',actor='arsalan')[0]['events'] if r['event']=='Sale']),1)
        for p in ['UPDATE','DELETE']:
            self.assertFalse(self.db.execute("select has_table_privilege(current_user,'audit_log',%s)",(p,)).fetchone()[0])

    def test_cashier(self):
        self.call('Staff',name='cashier',password=self.pw,current=self.pw)
        tok=self.login('cashier')[1]
        for action in ['Audit','BackupRead','Supplier']:
            with self.assertRaises(ValueError):self.call(action,tok)
        self.assertFalse(self.call('state',tok)[0]['owner'])

    def trusted(self):
        setup=self.call('Begin2FA',current=self.pw)[0]
        otp=self.sec.pyotp.TOTP(setup['secret'])
        self.call('Confirm2FA',otp=otp.at(self.now))
        self.now+=30
        kwargs=dict(current=self.pw,pin='048235',idle=300)
        self.assertIn('error',self.call('Trust',**kwargs)[0])
        result,self.token=self.call('Trust',otp=otp.at(self.now),**kwargs)
        self.assertEqual(result['cookieAge'],2592000)
        return otp

    def test_trust(self):
        otp=self.trusted()
        start=self.now
        old=self.token
        self.now+=300
        for action in ['state','Audit','BackupRead','Devices']:
            self.assertEqual(self.call(action)[0],{'auth':'pin'})
        self.assertIsNone(self.login()[1])
        self.assertEqual(self.call('Unlock',token='',pin='048235')[0],{'auth':'login'})
        result,self.token=self.call('Unlock',pin='048235')
        self.assertEqual(result['cookieAge'],2591700)
        self.assertEqual(self.call('state',old)[0],{'auth':'login'})
        self.assertTrue(self.call('state')[0]['mfa'])
        self.assertIn('error',self.call('Disable2FA',current=self.pw)[0])
        self.call('Lock')
        self.assertEqual(self.call('state')[0],{'auth':'pin'})
        self.now=start+2592000
        self.assertEqual(self.call('Unlock',pin='048235')[0],{'auth':'login'})

    def test_pin_limit(self):
        self.trusted()
        self.call('Lock')
        for i in range(4):
            self.assertIn('error',self.call('Unlock',pin='000000')[0])
        self.assertEqual(self.call('Unlock',pin='000000')[0],{'auth':'login'})
        self.assertEqual(self.call('Unlock',pin='048235')[0],{'auth':'login'})

    def test_revoke_trust(self):
        otp=self.trusted()
        self.now+=86400
        other=self.login(otp=otp.at(self.now))[1]
        target=next(d for d in self.call('Devices',other)[0]['devices'] if not d['current'])
        self.call('Revoke',other,id=target['device_id'])
        self.assertEqual(self.call('Unlock',pin='048235')[0],{'auth':'login'})

    def test_resolve_lost_response(self):
        key=str(uuid.uuid4())
        payload=dict(request=key,name='Test',brand='',category='demo',pack='Unit',price=500,barcode='',low=2)
        self.call('Product',**payload)
        self.assertTrue(self.call('Resolve',request=key)[0]['saved'])
        other=self.login('father')[1]
        with self.assertRaises(ValueError):self.call('Resolve',other,request=key)
        payload['request']=str(uuid.uuid4())
        for _ in range(2):
            self.assertFalse(self.call('Resolve',request=payload['request'])[0]['saved'])
        with self.assertRaises(ValueError):self.call('Product',**dict(payload,name='Delayed'))
        self.assertEqual(len(self.call('state')[0]['products']),1)

    def test_last_pack_race_and_restore(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier
        import psycopg, sqlite3
        from recover_records import restore
        # Separate schema in the disposable local cluster for committed writes.
        self.db.rollback()
        with self.db.transaction():
            self.db.execute('reset role')
            self.db.execute('create schema race')
            self.db.execute('set search_path to race')
            import cloud_init
            self.db.execute(cloud_init.schema())
            self.db.execute("insert into users(name,role) values('one','owner'),('two','owner')")
            self.db.execute(Path('security.sql').read_text())
            self.db.execute(Path('trusted.sql').read_text().replace('public.sessions','race.sessions'))
            self.db.execute("insert into products(name,price,pack) values('Test',50000,'Pack')")
            self.db.execute("insert into batches(product,lot,expiry,qty,cost) values(1,'Test','2099-01-01',1,30000)")
            for name in ('one','two'):
                self.db.execute("insert into sessions(sid,username,expires,last_seen) values(%s,%s,%s,%s)",(self.sec.digest(name),name,self.now+3600,self.now))
        try:
            barrier=Barrier(2)
            def attempt(name):
                with psycopg.connect(**self.connection_args,row_factory=self.shop.row_factory) as db:
                    db.execute('set search_path to race')
                    barrier.wait(timeout=5)
                    try:
                        with db.transaction():
                            db.execute('select pg_advisory_xact_lock(812750)')
                            sale=dict(action='Sale',request=str(uuid.uuid4()),items=[dict(batch=1,qty=1,price=50000)],paid=500,discount=0)
                            return self.sec.dispatch(self.shop.Store(db),sale,name,self.now)[0]['receipt']
                    except ValueError as e:
                        self.assertIn('Insufficient stock',str(e))
                        return None
            with ThreadPoolExecutor(2) as pool:
                self.assertEqual(list(pool.map(attempt,['one','two'])).count(None),1)
            records=self.call('BackupRead','one')[0]['records']
            with tempfile.TemporaryDirectory() as d:
                source=Path(d)/'copy.json'
                source.write_text(json.dumps(records))
                dest=Path(d)/'review.sqlite'
                restore(source,dest)
                db=sqlite3.connect(dest)
                try:
                    self.assertEqual(db.execute('select qty from batches').fetchone()[0],0)
                    self.assertEqual(db.execute('select count(*),sum(total),sum(paid) from docs').fetchone(),(1,50000,50000))
                    self.assertEqual(db.execute('select sum(delta) from moves').fetchone()[0],-1)
                finally:db.close()
        finally:
            self.db.rollback()
            self.db.execute('reset search_path')
            self.db.execute('drop schema race cascade')
            self.db.execute('set role practice_web')
            self.db.commit()
