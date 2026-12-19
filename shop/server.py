"""Arsalan Traders single-computer shop."""
import datetime as dt
import hashlib, secrets, sqlite3, json, os, sys, time, threading, webbrowser
from pathlib import Path
from decimal import Decimal, InvalidOperation
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from http.cookies import SimpleCookie

ROOT = Path(__file__).resolve().parent
HOME = Path(os.getenv("ARSALAN_HOME", Path.home() / "ArsalanTraders"))
DB = HOME / "shop.db"
PORT = 8080
sessions = {}
failures = []
lock = threading.Lock()

def now():
    return dt.datetime.now(dt.timezone(dt.timedelta(hours=5))).isoformat(timespec="seconds")

def today():
    return now()[:10]

def check(ok, message):
    if not ok:
        raise ValueError(message)

def word(value, optional=False):
    check(isinstance(value,str) and len(value)<=180 and (optional or value.strip()),"Check required text fields")
    return value.strip()

def integer(v):
    n=int(str(v))
    check(0<n<=100000000,"Enter a positive whole number")
    return n

def money(v):
    x=Decimal(str(v))*100
    check(x.is_finite() and 0<=x<=1000000000 and x==int(x),"Use a non-negative price with up to two decimals")
    return int(x)

def connect():
    c=sqlite3.connect(DB,timeout=10)
    c.row_factory=sqlite3.Row
    c.execute("pragma foreign_keys=on")
    return c

def init():
    HOME.mkdir(mode=0o700,parents=True,exist_ok=True)
    with connect() as c:
        c.executescript((ROOT/'schema.sql').read_text())

def snapshot(c,tag):
    path=HOME/(tag+'.sqlite')
    tmp=path.with_suffix('.tmp')
    dest=sqlite3.connect(tmp)
    try:
        c.backup(dest)
        check(dest.execute('pragma integrity_check').fetchone()[0]=='ok','Bad backup')
    finally:
        dest.close()
    tmp.replace(path)
    return path.name

def daily(c):
    tag='daily-'+today()
    if not (HOME/(tag+'.sqlite')).exists():
        snapshot(c,tag)
        for old in sorted(HOME.glob('daily-*.sqlite'))[:-30]:
            old.unlink()

def password(p,salt):
    check(isinstance(p,str) and 12<=len(p)<=128,'Password must be 12–128 characters')
    return hashlib.pbkdf2_hmac('sha256',p.encode(),salt,600000)

def add_user(c,d,role):
    salt=secrets.token_bytes(16)
    c.execute('insert into users values(?,?,?,?)',(word(d['name']),salt,password(d['password'],salt),role))

def rows(c,sql,args=()):
    return [dict(r) for r in c.execute(sql,args)]

def state(c,who):
    s=dict(user=who[0],owner=who[1]=='owner',today=today(),soon=str(dt.date.fromisoformat(today())+dt.timedelta(days=90)))
    for table in ['products','batches','parties','docs','lines','moves','sale_returns']:
        s[table]=rows(c,'select * from '+table+' order by id desc')
    if s["owner"]:
        s["staff"]=rows(c,"select name from users where role='cashier'")
    else:
        for b in s['batches']: b.pop('cost')
        for l in s['lines']: l.pop('cost')
        s['docs']=[r for r in s['docs'] if r['kind'] in ('Sale','Received','Sale return','Opening balance')]
        s['lines']=[r for r in s['lines'] if r['doc'] in {a['id'] for a in s['docs']}]
        s['parties']=[p for p in s['parties'] if p['kind']=='Customer']
        ids={p['id'] for p in s['parties']}
        s['docs']=[d for d in s['docs'] if d['party'] is None or d['party'] in ids]
        visible={d['id'] for d in s['docs']}
        s['moves']=[m for m in s['moves'] if m['doc'] in visible]
        s['lines']=[l for l in s['lines'] if l['doc'] in visible]
        for b in s['batches']: b.pop('supplier',None)
    return s

def save(c,who,d):
    q=c.execute
    action=d['action']
    check(who[1]=='owner' or action in ('Sale','Received','Customer'),'Owner permission required')
    def doc(kind,total,paid,party=None,note=''):
        return q('insert into docs(kind,total,paid,party,note,created,staff,request) values(?,?,?,?,?,?,?,?)',
                 (kind,total,paid,party,note,now(),who[0],word(d['request']))).lastrowid
    def move(batch,n,reason,ref=None):
        q('insert into moves(batch,delta,reason,doc,created,staff) values(?,?,?,?,?,?)',(batch,n,reason,ref,now(),who[0]))
    def account(kind):
        i=integer(d['party'])
        check(q('select 1 from parties where id=? and kind=?',(i,kind)).fetchone(),'Select a '+kind)
        return i
    if action=="Reset":
        name=word(d["name"])
        salt=secrets.token_bytes(16)
        check(q("update users set salt=?,digest=? where name=? and role='cashier'",(salt,password(d["password"],salt),name)).rowcount,"Unknown cashier")
        for token,user in list(sessions.items()):
            if user[0].lower()==name.lower(): sessions.pop(token,None)
    elif action=="Staff":
        add_user(c,d,'cashier')
    elif action in ('Customer','Supplier'):
        q('insert into parties(kind,name,phone) values(?,?,?)',(action,word(d['name']),word(d['phone'],True)))
    elif action=='Product':
        fields=(word(d['name']),word(d['brand'],True),word(d['category']),word(d['pack']),word(d['barcode'],True) or None,money(d['price']),integer(d['low']))
        if d.get('id'):
            check(q('update products set name=?,brand=?,category=?,pack=?,barcode=?,price=?,low=? where id=?',(*fields,integer(d['id']))).rowcount,'Missing product')
        else:
            q('insert into products(name,brand,category,pack,barcode,price,low) values(?,?,?,?,?,?,?)',fields)
    elif action=='Archive':
        i=integer(d['id'])
        check(not q('select 1 from batches where product=? and qty>0',(i,)).fetchone(),'Remove remaining stock first')
        q('update products set archived=1-archived where id=?',(i,))
    elif action=='Expense':
        n=money(d['amount'])
        check(n>0,'Enter an amount')
        doc(action,n,n,note=word(d['note']))
    elif action in ('Received','Paid'):
        i=account('Customer' if action=='Received' else 'Supplier')
        due=q('select coalesce(sum(total-paid),0) from docs where party=?',(i,)).fetchone()[0]
        n=money(d['amount'])
        check(0<n<=due,'Check outstanding balance')
        doc(action,0,n,i)
    elif action=='Opening balance':
        party=integer(d['party'])
        check(q('select 1 from parties where id=?',(party,)).fetchone(),'Select an account')
        check(not q("select 1 from docs where party=? and kind='Opening balance'",(party,)).fetchone(),'Opening balance already recorded')
        n=money(d['amount'])
        check(n>0,'Enter a positive balance')
        doc(action,n,0,party,word(d['note']))
    elif action in ('Purchase','Opening stock'):
        p=integer(d['product'])
        check(q('select 1 from products where id=? and archived=0',(p,)).fetchone(),'Select active product')
        expiry=dt.date.fromisoformat(d['expiry']).isoformat()
        check(expiry>today(),'Choose a future expiry date')
        n=integer(d['qty'])
        cost=money(d['cost'])
        paid=money(d['paid']) if action=='Purchase' else 0
        check(paid<=cost*n,'Payment exceeds purchase')
        party=account('Supplier') if action=='Purchase' else None
        ref=doc(action,n*cost,paid,party,word(d['note'],True))
        batch=q('insert into batches(product,lot,expiry,qty,cost,supplier) values(?,?,?,?,?,?)',(p,word(d['lot']),expiry,n,cost,party)).lastrowid
        q('insert into lines(doc,batch,qty,price,cost,label) select ?,?,?,?,?,name||\' \'||pack from products where id=?',(ref,batch,n,cost,cost,p))
        move(batch,n,action,ref)
    elif action in ('Write-off','Supplier return'):
        i=integer(d['batch'])
        n=integer(d['qty'])
        b=q('select * from batches where id=?',(i,)).fetchone()
        check(b and n<=b['qty'],'Insufficient stock')
        reason=word(d['note'])
        amount=b['cost']*n
        if action=='Supplier return':
            check(b['supplier'] is not None,'Opening stock has no linked supplier; use Write-off if necessary')
            refund=money(d['refund'])
            due=q('select sum(total-paid) from docs where party=?',(b['supplier'],)).fetchone()[0]
            check(refund<=amount and amount-refund<=due,'Check refund and supplier balance')
            ref=doc(action,-amount,-refund,b['supplier'],reason)
        else:
            ref=doc(action,amount,amount,note=reason)
        q('update batches set qty=qty-? where id=?',(n,i))
        move(i,-n,reason,ref)
    elif action=='Sale return':
        line_id=integer(d['line'])
        l=q("select l.*,d.total,d.party from lines l join docs d on d.id=l.doc where l.id=? and d.kind='Sale'",(line_id,)).fetchone()
        check(l,'Select an original sale line')
        n=integer(d['qty'])
        prior=q('select coalesce(sum(qty),0) from sale_returns where sale_line=?',(line_id,)).fetchone()[0]
        check(prior+n<=l['qty'],'Return exceeds original quantity')
        # Allocate the original invoice discount by cumulative gross value, then
        # allocate that line net amount by cumulative returned quantity.
        siblings=q('select id,qty,price from lines where doc=? order by id',(l['doc'],)).fetchall()
        gross=sum(x['qty']*x['price'] for x in siblings)
        before=sum(x['qty']*x['price'] for x in siblings if x['id']<line_id)
        line_gross=l['qty']*l['price']
        net=(l['total']*(before+line_gross)//gross-l['total']*before//gross) if gross else 0
        amount=net*(prior+n)//l['qty']-net*prior//l['qty']
        refund=money(d['refund'])
        due=q('select coalesce(sum(total-paid),0) from docs where party=?',(l['party'],)).fetchone()[0] if l['party'] else 0
        check(refund<=amount and amount-refund<=due,'Cash refund or credit reduction exceeds available balance')
        restocked=d.get('restock')=='yes'
        batch=q('select b.*,p.archived from batches b join products p on p.id=b.product where b.id=?',(l['batch'],)).fetchone()
        check(not restocked or (batch['expiry']>today() and not batch['archived']),'Expired or archived stock cannot be restocked')
        ref=doc(action,-amount,-refund,l['party'],word(d['note']))
        q('insert into sale_returns(doc,sale_line,qty,restocked) values(?,?,?,?)',(ref,line_id,n,int(restocked)))
        q('insert into lines(doc,batch,qty,price,cost,label) values(?,?,?,?,?,?)',(ref,l['batch'],n,l['price'],l['cost'] if restocked else 0,l['label']))
        if restocked:
            q('update batches set qty=qty+? where id=?',(n,l['batch']))
            move(l['batch'],n,'Customer return',ref)
        return ref
    elif action=='Sale':
        check(isinstance(d['items'],list) and 0<len(d['items'])<=100,'Add items first')
        total=0
        lines=[]
        for item in d['items']:
            i=integer(item['batch'])
            n=integer(item['qty'])
            b=q('select b.*,p.name,p.pack,p.price from batches b join products p on p.id=b.product where b.id=? and p.archived=0',(i,)).fetchone()
            check(b and b['expiry']>today(),'Expired or inactive stock')
            check(b['price']==item['price'],'Price changed. Reload checkout')
            check(q('update batches set qty=qty-? where id=? and qty>=?',(n,i,n)).rowcount,'Insufficient stock')
            total+=n*b['price']
            lines.append((i,n,b['price'],b['cost'],b['name']+' '+b['pack']))
        discount=money(d['discount'])
        paid=money(d['paid'])
        check(paid<=total-discount,'Check discount and payment')
        party=account('Customer') if d.get('party') else None
        check(party or paid==total-discount,'Select customer for credit')
        ref=doc(action,total-discount,paid,party)
        for line in lines:
            q('insert into lines(doc,batch,qty,price,cost,label) values(?,?,?,?,?,?)',(ref,*line))
            move(line[0],-line[1],action,ref)
        return ref
    else:
        raise ValueError('Unknown action')

def handle(c,d,token):
    a=d['action']
    if a=='logout':
        sessions.pop(token,None)
        return {},''
    if a in ('setup','login'):
        if a=='setup':
            check(not c.execute('select 1 from users').fetchone(),'Already configured')
            add_user(c,d,'owner')
            c.commit()
        t=time.monotonic()
        failures[:]=[x for x in failures if t-x<60]
        check(len(failures)<6,'Wait one minute before retrying')
        failures.append(t)
        u=c.execute('select * from users where name=?',(word(d['name']),)).fetchone()
        check(u and secrets.compare_digest(password(d['password'],u['salt']),u['digest']),'Invalid credentials')
        failures.pop()
        token=secrets.token_urlsafe(32)
        sessions[token]=(u['name'],u['role'],t+28800)
        return {},token
    who=sessions.get(token)
    if not who or time.monotonic()>who[2]:
        return {'auth': 'login' if c.execute('select 1 from users').fetchone() else 'setup'},''
    daily(c)
    if a=='state': return state(c,who),None
    if a=='Backup':
        check(who[1]=='owner','Owner only')
        return {'file':snapshot(c,'manual-'+str(time.time_ns()))},None
    c.execute('begin immediate')
    result=save(c,who,d)
    c.commit()
    return {'receipt':result},None

class Handler(BaseHTTPRequestHandler):
    def end_headers(self):
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Security-Policy',"default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        super().end_headers()
    def send(self,data,mime,code=200,token=None):
        self.send_response(code)
        self.send_header('Content-Type',mime+'; charset=utf-8')
        self.send_header('Content-Length',str(len(data)))
        if token is not None:
            self.send_header('Set-Cookie','sid='+token+'; Path=/; HttpOnly; SameSite=Strict')
        self.end_headers()
        self.wfile.write(data)
    def do_GET(self):
        assets={'/':('index.html','text/html'),'/app.js':('app.js','text/javascript'),'/style.css':('style.css','text/css')}
        if self.path not in assets: return self.send_error(404)
        path,mime=assets[self.path]
        self.send((ROOT/path).read_bytes(),mime)
    def do_POST(self):
        host='127.0.0.1:'+str(self.server.server_port)
        if self.path!='/api' or self.headers.get('Host')!=host or self.headers.get('Origin')!='http://'+host or self.headers.get('Content-Type')!='application/json':
            return self.send_error(403)
        code,token=200,None
        try:
            length=int(self.headers['Content-Length'])
            check(0<length<100000,'Invalid size')
            d=json.loads(self.rfile.read(length))
            sid=SimpleCookie(self.headers.get('Cookie','')).get('sid')
            with lock:
                c=connect()
                try: data,token=handle(c,d,sid.value if sid else '')
                finally: c.close()
        except (ValueError,KeyError,TypeError,InvalidOperation,OverflowError) as e:
            data,code={'error':str(e) if isinstance(e,ValueError) else 'Check your entries'},400
        except sqlite3.IntegrityError:
            data,code={'error':'Duplicate or invalid record. Check existing entries.'},409
        except (sqlite3.Error,OSError):
            data,code={'error':'Storage error. Check disk and backup folder.'},500
        self.send(json.dumps(data).encode(),'application/json',code,token)

if __name__=='__main__':
    init()
    with ThreadingHTTPServer(('127.0.0.1',PORT),Handler) as server:
        url='http://127.0.0.1:8080'
        print(url,HOME,flush=True)
        if '--headless' not in sys.argv: webbrowser.open(url)
        server.serve_forever()
