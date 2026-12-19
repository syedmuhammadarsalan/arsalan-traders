import tempfile, unittest, threading, json, http.client, uuid, sqlite3
from pathlib import Path
import server as s

class Shop(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        s.HOME=Path(temp.name)
        s.DB=s.HOME/'shop.db'
        s.init()
        self.http=s.ThreadingHTTPServer(('127.0.0.1',0),s.Handler)
        threading.Thread(target=self.http.serve_forever,daemon=True).start()
        self.addCleanup(self.http.server_close)
        self.addCleanup(self.http.shutdown)
        self.cookie=''
        self.call('setup',name='owner',password='sample-only-123')
        self.call('Supplier',name='ABC',phone='')
        self.call('Customer',name='Ali',phone='')
        self.call('Product',name='Test',brand='',pack='1L',category='test',barcode='',price=500,low=3)
        self.call('Purchase',product=1,party=1,expiry='2099-01-01',note='',cost=300,qty=10,paid=2000,lot='ABC')
    def call(self,action,ok=True,**data):
        port=self.http.server_port
        h=http.client.HTTPConnection('127.0.0.1',port)
        data.setdefault('request',str(uuid.uuid4()))
        h.request('POST','/api',json.dumps(dict(action=action,**data)),{'Content-Type':'application/json','Origin':'http://127.0.0.1:'+str(port),'Cookie':self.cookie})
        r=h.getresponse()
        if r.getheader('Set-Cookie'): self.cookie=r.getheader('Set-Cookie').split(';')[0]
        result=json.loads(r.read())
        h.close()
        self.assertEqual(r.status==200,ok,result)
        return result
    def test_ledger(self):
        sale=dict(items=[dict(batch=1,qty=3,price=50000)],party=2,paid=1000,discount=100,request='abc')
        self.call('Sale',**sale)
        self.call('Sale',False,**sale)
        a=self.call('state')
        self.assertEqual(a['batches'][0]['qty'],7)
        self.assertEqual(a['docs'][0]['total'],140000)
        self.call('Received',False,party=2,amount=401)
        self.call('Received',party=2,amount=400)
        self.call('Supplier return',batch=1,qty=2,refund=0,note='return')
        self.call('Paid',party=1,amount=400)
        self.call('Expense',amount=25,note='transport')
        self.call('Write-off',batch=1,qty=5,note='damaged')
        self.call('Archive',id=1)
        self.assertEqual(len(self.call('state')['moves']),4)
        path=s.HOME/self.call('Backup')['file']
        import restore
        self.call("Expense",amount=5,note="after backup")
        restore.restore(path)
        self.assertEqual(len(self.call("state")["docs"]),7)
        with sqlite3.connect(path) as db:
            self.assertEqual(db.execute('select count(*) from docs').fetchone()[0],7)
    def test_rollback_and_expiry(self):
        item=dict(batch=1,qty=6,price=50000)
        self.call('Sale',False,items=[item,item],paid=6000,discount=0)
        self.assertEqual(self.call('state')['batches'][0]['qty'],10)
        with s.connect() as c:c.execute('update batches set expiry=?',(s.today(),))
        self.call('Sale',False,items=[item],paid=3000,discount=0)
        self.call('Archive',False,id=1)
        self.call('Expense',False,note='test',amount=-1)
    def test_opening_stock_and_balances(self):
        self.call('Opening stock',product=1,expiry='2099-01-01',note='Stock count',cost=300,qty=5,lot='COUNT')
        self.call('Opening balance',party=2,amount=1234,note='Carried forward')
        self.call('Opening balance',False,party=2,amount=1234,note='Duplicate')
        a=self.call('state')
        self.assertEqual(sum(b['qty'] for b in a['batches']),15)
        self.assertEqual(sum(d['total']-d['paid'] for d in a['docs'] if d['party']==2),123400)
        self.assertEqual(sum(d['total']-d['paid'] for d in a['docs'] if d['party']==1),100000)
        self.call('Supplier return',False,batch=2,qty=1,refund=50,note='Return')
    def test_discounted_returns(self):
        # Split a discounted sale into lines and return individual packs.
        invoice=self.call('Sale',items=[dict(batch=1,qty=2,price=50000),dict(batch=1,qty=1,price=50000)],party=2,paid=1000,discount=100)['receipt']
        a=self.call('state')
        lines=sorted([l for l in a['lines'] if l['doc']==invoice],key=lambda l:l['id'])
        self.call('Sale return',line=lines[0]['id'],qty=1,refund=66.66,note='Customer return',restock='yes')
        self.call('Sale return',line=lines[0]['id'],qty=1,refund=466.67,note='Customer return',restock='yes')
        self.call('Sale return',False,line=lines[0]['id'],qty=1,refund=0,note='Over return',restock='yes')
        self.call('Sale return',line=lines[1]['id'],qty=1,refund=466.67,note='Damaged return',restock='no')
        a=self.call('state')
        self.assertEqual(a['batches'][0]['qty'],9)
        self.assertEqual(sum(d['total'] for d in a['docs'] if d['kind']=='Sale return'),-140000)
        self.assertEqual(sum(d['paid'] for d in a['docs'] if d['kind']=='Sale return'),-100000)
        self.assertEqual(sum(d['total']-d['paid'] for d in a['docs'] if d['party']==2),0)
        self.assertEqual(sum(l['qty']*l['cost'] for l in a['lines'] if any(d['id']==l['doc'] and d['kind']=='Sale return' for d in a['docs'])),60000)
    def test_legacy_backup(self):
        import restore
        with s.connect() as c:
            c.execute('drop table sale_returns')
        with s.connect() as c: path=s.HOME/s.snapshot(c,'legacy')
        restore.restore(path)
        self.assertEqual(self.call('state')['sale_returns'],[])
    def test_access(self):
        staff=dict(name='cashier',password='temporary-12345')
        self.call('Staff',**staff)
        self.call('logout')
        self.assertEqual(self.call('state')['auth'],'login')
        self.call('login',**staff)
        self.call('Backup',False)
        self.call('Expense',False,amount=100,note='test')
        self.assertNotIn('cost',self.call('state')['batches'][0])

if __name__=='__main__': unittest.main()
