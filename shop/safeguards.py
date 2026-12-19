"""Private practice operations. Caller holds the transaction-wide shop lock."""
import datetime
import hashlib
import hmac
import re
import json
import os
import secrets

import pyotp
import qrcode
from cryptography.fernet import Fernet
import server

TRUST = 30*86400

def pin_proof(token, pin):
    # Bind proof to both the opaque browser cookie and a server-side secret.
    key=os.environ['PRACTICE_MFA_KEY'].encode()
    return hmac.digest(key,('unlock-v1:'+token+':'+pin).encode(),'sha256').hex()


IDLE = 1800
MAX_AGE = 28800
check = server.check
word = server.word


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def cipher():
    return Fernet(os.environ['PRACTICE_MFA_KEY'].encode())


def device_label(agent):
    system = next((x for x in ['Android','iPhone','iPad','Windows','Macintosh','Linux'] if x in agent),'Device')
    browser = next((x for x in ['Edg','Firefox','Chrome','Safari'] if x in agent),'Browser')
    return system+' / '+browser


def step_for(secret, value, now, last=-1):
    otp = pyotp.TOTP(secret)
    for step in (now//30,now//30-1,now//30+1):
        if step > last and step >= 0 and secrets.compare_digest(otp.at(step*30).encode(), str(value).strip().encode()):
            return step
    return None


def event(q, actor, action, detail=''):
    q('insert into audit_log(recorded,actor,event,detail) values(?,?,?,?)',
      (server.now(),actor,action,detail))


def verify_password(user, password):
    if not isinstance(password,str) or not 12<=len(password)<=128:
        return False
    proof = server.password(password,user['salt'] if user and user['salt'] else bytes(16))
    return bool(user and user['digest'] and secrets.compare_digest(proof,user['digest']))


def dispatch(store,data,token,now,agent=''):
    q=store.execute
    def one(sql,*args):
        return q(sql,args).fetchone()
    def rows(sql,*args):
        return server.rows(store,sql,args)
    action=data['action']
    sid=digest(token)
    device=device_label(agent)
    auth=action in ('login','recover')
    if auth:
        username=word(data['name'])
        user=one('select * from users where lower(name)=lower(?)',username)
        name=user['name'] if user else 'Unknown account'
    else:
        user=one('select u.*,s.expires,s.last_seen,s.device_id,s.pin_proof,s.trust_until,s.pin_failures,s.idle_seconds from sessions s join users u on u.name=s.username where s.sid=?',sid)
        if not user:
            return {'auth':'login'},None
        name=user['name']
        trusted=user['trust_until']>now and bool(user['pin_proof'])
        locked=user['expires']<=now or user['last_seen']<=now-user['idle_seconds']
        if action=='logout' or (locked and not trusted):
            q('delete from sessions where sid=?',(sid,))
            event(q,name,'Signed out',device)
            return {'auth':'login'},''
        if action=='Lock':
            q('update sessions set last_seen=0 where sid=?',(sid,))
            if not trusted:
                q('delete from sessions where sid=?',(sid,))
            return {'auth':'pin' if trusted else 'login'},None if trusted else ''
        if action=='Unlock':
            if not trusted or not one('select 1 from factors where username=?',name):
                return {'auth':'login'},''
            pin=str(data.get('pin',''))
            if not secrets.compare_digest(user['pin_proof'],pin_proof(token,pin)):
                attempts=user['pin_failures']+1
                event(q,name,'Failed PIN unlock',device)
                if attempts>=5:
                    q('delete from sessions where sid=?',(sid,))
                    event(q,name,'Trust removed after failed PINs',device)
                    return {'auth':'login'},''
                q('update sessions set pin_failures=?,last_seen=0 where sid=?',(attempts,sid))
                return {'error':f'Incorrect PIN. {5-attempts} attempts left.'},None
            return issue_trust(store,sid,name,device,user['device_id'],now,user['trust_until'],user['idle_seconds'],pin,'Unlocked')
        if locked:
            return {'auth':'pin'},None
        if action!='status':
            q('update sessions set last_seen=? where sid=?',(now,sid))
    bucket=digest(name.casefold())
    def fail():
        q('insert into attempts(stamp,bucket) values(?,?)',(now,bucket))
        event(q,name,'Failed '+action,device)
        return {'error':'Invalid credentials or code. Check your details or wait for a fresh code.'},None

    if auth or action in ('Begin2FA','Confirm2FA','Disable2FA','Password','Reset','Staff','Trust'):
        q('delete from attempts where stamp<=?',(now-60,))
        if one('select count(*) from attempts where bucket=?',bucket)[0]>=6:
            return {'error':'Please wait one minute before retrying this account.'},None
    factor=one('select * from factors where username=?',name) if user else None

    def verify_factor(allow_rescue=False):
        if not factor:
            return True
        value=str(data.get('otp','')).strip()
        secret=cipher().decrypt(factor['secret'].encode()).decode()
        step=step_for(secret,value,now,factor['last_step'])
        if step is not None:
            q('update factors set last_step=? where username=?',(step,name))
            return True
        if allow_rescue and secrets.compare_digest(factor['rescue'],digest(value)):
            q('delete from factors where username=?',(name,))
            q('delete from sessions where username=?',(name,))
            event(q,name,'Two-step recovery used',device)
            return True
        return False

    if auth:
        q('delete from sessions where trust_until<=? and (expires<=? or last_seen<=?-idle_seconds)',(now,now,now))
        if action=='recover':
            code=one('select digest from owner_codes where username=? and expires>?',name,now)
            if not user or not code or not secrets.compare_digest(code[0],digest(word(data['code']))) or not verify_factor(True):
                return fail()
            salt=secrets.token_bytes(16)
            q('update users set salt=?,digest=? where name=?',(salt,server.password(data['password'],salt),name))
            q('delete from owner_codes where username=?',(name,))
            q('delete from sessions where username=?',(name,))
            event(q,name,'Owner password set',device)
            return {'changed':True},''
        if not verify_password(user,data.get('password')) or not verify_factor(True):
            return fail()
        q('delete from sessions where sid=?',(sid,))
        token=secrets.token_urlsafe(32)
        q('insert into sessions(sid,username,expires,last_seen,device,device_id) values(?,?,?,?,?,?)',
          (digest(token),name,now+MAX_AGE,now,device,secrets.token_hex(16)))
        event(q,name,'Signed in',device)
        return {},token

    owner=user['role']=='owner'
    who=(name,user['role'])
    if action in ('state','status'):
        expiry=min(user['expires'],(user['last_seen'] if action=='status' else now)+user['idle_seconds'])
        if action=='status':
            return {'expires':expiry,'user':name},None
        return dict(server.state(store,who),cloud=True,pendingScope=digest("pending:"+name),expires=expiry,mfa=bool(factor),trustedUntil=user['trust_until'] if trusted else 0,idle=user['idle_seconds']),None
    if action=='Resolve':
        # The same transaction lock serializes this check with any delayed write.
        request=word(data['request'])
        check(re.fullmatch(r'[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}',request),'Invalid reference')
        prior=one('select actor,fingerprint,receipt from submissions where request=?',request)
        if prior:
            check(prior[0]==name,'Different account')
            return {'saved':prior[1]!='cancelled','receipt':prior[2]},None
        q("insert into submissions(request,actor,fingerprint) values(?,?,'cancelled')",(request,name))
        event(q,name,'Unconfirmed request cancelled',device)
        return {'saved':False},None
    if action=='Devices':
        devices=rows('select device_id,device,last_seen,expires,trust_until,sid from sessions where username=? and (trust_until>? or (expires>? and last_seen>?-idle_seconds)) order by last_seen desc',name,now,now,now)
        for d in devices:
            d['current']=d.pop('sid')==sid
        return {'devices':devices},None
    if action=='Revoke':
        target=one('select device from sessions where username=? and device_id=? and sid<>?',name,word(data['id']),sid)
        check(target,'Session no longer available')
        q('delete from sessions where username=? and device_id=?',(name,data['id']))
        event(q,name,'Device signed out',target[0])
        return {},None
    if action=='Audit':
        check(owner,'Owners only')
        args=[]
        sql='select id,recorded,actor,event,detail from audit_log where 1=1'
        for field,clause in [('actor','lower(actor)=lower(?)'),('date','substr(recorded,1,10)=?'),('before','id<?')]:
            if data.get(field):
                sql+=' and '+clause
                args.append(int(data[field]) if field=='before' else word(data[field]))
        return {'events':rows(sql+' order by id desc limit 100',*args)},None
    if action=='BackupRead':
        check(owner,'Owners only')
        event(q,name,'Backup requested',device)
        return {'records':{t:rows('select * from '+t+' order by id') for t in
                ['products','parties','batches','docs','lines','moves','sale_returns']}},None
    if action in ('Begin2FA','Disable2FA','Password','Staff','Reset','Trust'):
        if not verify_password(user,data.get('current')) or not verify_factor():
            return fail()
    if action=='Trust':
        check(factor,'Set up two-step login first')
        pin=str(data.get('pin',''))
        idle=int(data.get('idle',900))
        check(idle in (300,900,1800) and re.fullmatch('[0-9]{6}',pin),'Choose a six-digit PIN and lock time')
        return issue_trust(store,sid,name,device,user['device_id'],now,now+TRUST,idle,pin,'Trusted browser')
    if action=='Begin2FA':
        check(not factor,'Already enabled')
        secret=pyotp.random_base32()
        q('delete from enrollment where sid=?',(sid,))
        q('insert into enrollment(sid,secret,until_at) values(?,?,?)',
          (sid,cipher().encrypt(secret.encode()).decode(),now+600))
        qr=qrcode.QRCode(border=4)
        qr.add_data(pyotp.TOTP(secret).provisioning_uri(name=name,issuer_name='Arsalan Traders'))
        return {'secret':secret,'matrix':qr.get_matrix()},None
    if action=='Confirm2FA':
        pending=one('select secret from enrollment where sid=? and until_at>?',sid,now)
        if not pending or factor:
            return {'error':'Start authenticator setup again.'},None
        secret=cipher().decrypt(pending[0].encode()).decode()
        step=step_for(secret,data.get('otp'),now)
        if step is None:
            return fail()
        rescue=secrets.token_hex(16)
        q('insert into factors(username,secret,last_step,rescue) values(?,?,?,?)',
          (name,pending[0],step,digest(rescue)))
        q('delete from enrollment where sid=?',(sid,))
        q('delete from sessions where username=? and sid<>?',(name,sid))
        event(q,name,'Two-step login enabled',device)
        return {'rescue':rescue},None
    if action in ('Disable2FA','Password'):
        if action=='Password':
            salt=secrets.token_bytes(16)
            q('update users set salt=?,digest=? where name=?',(salt,server.password(data['password'],salt),name))
            event(q,name,'Password changed',device)
        else:
            check(factor,'Already disabled')
            q('delete from factors where username=?',(name,))
            event(q,name,'Two-step login disabled',device)
        q('delete from owner_codes where username=?',(name,))
        q('delete from sessions where username=?',(name,))
        return {'changed':True},''

    if action in ('Reset','Staff'):
        server.save(store,who,data)
        if action=='Reset':
            q('delete from sessions where username=?',(word(data['name']),))
        event(q,name,'Cashier password reset' if action=='Reset' else 'Cashier created',word(data['name']))
        return {},None

    # Retry identical writes without duplicating stock movements or ledger entries.
    check(action in ('Sale','Received','Customer','Supplier','Product','Archive','Expense',
                     'Paid','Opening balance','Purchase','Opening stock','Write-off','Supplier return','Sale return'),
          'Unknown operation')
    request=word(data['request'])
    fingerprint=digest(json.dumps(data,sort_keys=True,separators=(',',':')))
    prior=one('select actor,fingerprint,receipt from submissions where request=?',request)
    if prior:
        check(prior[0]==name and prior[1]==fingerprint,'This request has already been used')
        return {'receipt':prior[2],'replayed':True},None
    old=None
    if action in ('Product','Archive') and data.get('id'):
        old=one('select name,price,archived from products where id=?',server.integer(data['id']))
    receipt=server.save(store,who,data)
    q('insert into submissions(request,actor,fingerprint,receipt) values(?,?,?,?)',
      (request,name,fingerprint,receipt))
    if action=='Product':
        detail=word(data['name'])+' · Rs '+str(data['price'])
        if old:
            detail=old['name']+' · Rs %.2f → '%(old['price']/100)+detail
    elif action=='Archive':
        detail=old['name']+(' restored' if old['archived'] else ' archived')
    elif action in ('Customer','Supplier'):
        detail=word(data['name'])
    else:
        doc=one('select id,total,paid,party from docs where request=?',request)
        detail='#%d · total Rs %.2f · paid Rs %.2f'%(doc[0],doc[1]/100,doc[2]/100)
        if doc[3]:
            detail+=' · account #'+str(doc[3])
        if data.get('qty'):
            detail+=' · '+str(server.integer(data['qty']))+' packs'
        if action=='Sale':
            detail+=' · '+str(sum(server.integer(i['qty']) for i in data['items']))+' packs'
    event(q,name,action,detail)
    if hasattr(store,'db'):
        q('select public.snapshot_records()')
    return {'receipt':receipt},None


def issue_trust(store,sid,name,device,device_id,now,until,idle,pin,action):
    # Rotate the bearer cookie without extending the original trust deadline.
    q=store.execute
    token=secrets.token_urlsafe(32)
    q('delete from sessions where sid=?',(sid,))
    q('insert into sessions(sid,username,expires,last_seen,device,device_id,pin_proof,trust_until,idle_seconds) values(?,?,?,?,?,?,?,?,?)',
      (digest(token),name,min(now+MAX_AGE,until),now,device,device_id,pin_proof(token,pin),until,idle))
    event(q,name,action,device)
    return {'cookieAge':until-now},token
