// Only loaded by the private practice build.
const otpInput=()=>field('otp','Authenticator or recovery code (if enabled)','password','',true);
const verifyFields=()=>field('current','Your current password','password')+(S.mfa?field('otp','Fresh authenticator code','password'):'');
const localDate=seconds=>new Date(seconds*1000).toLocaleString('en-PK',{timeZone:'Asia/Karachi'});
let activityFilter={}, activityRows=[];
const pinField=(key,label)=>'<label>'+label+'<input required type="password" inputmode="numeric" pattern="[0-9]{6}" maxlength="6" autocomplete="off" name="'+key+'"></label>';
function securityPanel(){
 return '<section><h2>Account security</h2><p>Two-step login is '+(S.mfa?'on':'off')+'. Locks after '+S.idle/60+' minutes without server activity or 8 hours total.</p>'+
 (S.trustedUntil?'<p>PIN unlock until '+esc(localDate(S.trustedUntil))+' (Pakistan time). Signing out removes trust.</p>':'')+
 '<div class="bar">'+(S.mfa?btn(S.trustedUntil?'Change PIN or lock time':'Trust this browser','Trust'):'')+
 (S.trustedUntil?btn('Lock now','Lock'):'')+
 (S.mfa?btn('Turn off two-step login','Disable2FA'):btn('Set up authenticator','Begin2FA'))+
 btn('Change password','Password')+btn('Signed-in devices','Devices')+'</div></section>';
}
function secureDialog(a){
 if(a==='Trust'){
  popup('Trust this browser for 30 days','<p>Only use this on your personal phone or laptop. Choose a unique PIN. Five wrong attempts remove trust. Signing out removes it too.</p>'+
   form('Trust',verifyFields()+pinField('pin','New six-digit PIN')+pinField('repeat','Repeat PIN')+
    pick('idle','Lock after inactivity',[[300,'5 minutes'],[900,'15 minutes'],[1800,'30 minutes']],S.trustedUntil?S.idle:900),'Trust this browser'));
  return true;
 }
 const titles={Begin2FA:'Set up authenticator',Disable2FA:'Turn off two-step login',Password:'Change password'};
 if(titles[a]){
  const extra=a==='Password'?field('password','New password (12–128 characters)','password')+field('confirm','Repeat new password','password'):'';
  popup(titles[a],form(a,verifyFields()+extra,'Continue'));
  return true;
 }
 return false;
}
async function showDevices(){
 const {devices}=await api({action:'Devices'});
 popup('Signed-in devices','<p>Only your sessions. Times shown in Pakistan.</p>'+table('Device|Last active|',devices.map(d=>[esc(d.device)+(d.trust_until?' · PIN until '+esc(localDate(d.trust_until)):''),d.last_seen?esc(localDate(d.last_seen)):'Locked',d.current?'This device':btn('Sign out','Revoke',d.device_id)])));
}
function enrollment(x){
 popup('Verify your authenticator','<p>Scan this code in your authenticator app, or enter the setup key manually. Keep both private.</p><canvas id="qr" aria-label="Authenticator QR code"></canvas><code class="key">'+esc(x.secret)+'</code>'+
 form('Confirm2FA',field('otp','Six-digit code','text'),'Enable two-step login'));
 const canvas=$('#qr'),m=x.matrix;
 canvas.width=canvas.height=m.length*6;
 const ctx=canvas.getContext('2d');
 ctx.fillStyle='#fff';ctx.fillRect(0,0,canvas.width,canvas.height);ctx.fillStyle='#000';
 m.forEach((row,y)=>row.forEach((dark,i)=>{if(dark)ctx.fillRect(i*6,y*6,6,6)}));
}
async function showActivity(more=false){
 const before=more?activityRows.at(-1)?.id:undefined;
 const {events}=await api({action:'Audit',...activityFilter,before});
 if(page!=='Activity logs')return;
 activityRows=more?activityRows.concat(events):events;
 $('#activity').innerHTML=table('Pakistan time|Account|Action|Details',activityRows.map(e=>[esc(e.recorded.slice(0,19).replace('T',' ')),esc(e.actor),esc(e.event),esc(e.detail)]))+
 '<div class="bar">'+(events.length===100?btn('Load older entries','older'):'')+btn('Export displayed entries','auditExport')+'</div>';
}
function saveFile(content,type,filename){
 const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([content],{type}));a.download=filename;a.click();
 setTimeout(()=>URL.revokeObjectURL(a.href),2000);
}
function auditExport(){
 const cell=v=>'"'+String(v).replace(/^([\s]*[=+@-])/,"'$1").replaceAll('"','""')+'"';
 const lines=activityRows.map(e=>[e.id,e.recorded,e.actor,e.event,e.detail].map(cell).join(','));
 saveFile('\ufeffID,Time,Account,Event,Details\r\n'+lines.join('\r\n'),'text/csv','activity-'+S.today+'.csv');
}
async function sealRecords(records,phrase){
 const enc=new TextEncoder(),salt=crypto.getRandomValues(new Uint8Array(16)),iv=crypto.getRandomValues(new Uint8Array(12));
 const material=await crypto.subtle.importKey('raw',enc.encode(phrase),'PBKDF2',false,['deriveKey']);
 const key=await crypto.subtle.deriveKey({name:'PBKDF2',salt,iterations:600000,hash:'SHA-256'},material,{name:'AES-GCM',length:256},false,['encrypt']);
 const magic=enc.encode('ATBK1');
 const encrypted=await crypto.subtle.encrypt({name:'AES-GCM',iv,additionalData:magic},key,enc.encode(JSON.stringify(records)));
 return new Blob([magic,salt,iv,encrypted]);
}
async function secureBackup(d){
 if(d.phrase.length<16||d.phrase!==d.confirm)throw Error('Enter the same passphrase twice, at least 16 characters.');
 const result=await api({action:secureMode?'BackupRead':'state'});
 if(!secureMode&&!result.owner)return lockScreen();
 const records=secureMode?result.records:Object.fromEntries(['products','batches','parties','docs','lines','moves','sale_returns'].map(k=>[k,result[k]]));
 const sealed=await sealRecords(records,d.phrase);
 saveFile(sealed,'application/octet-stream','practice-'+S.today+'.atbk');
 modal.close();modal.innerHTML='';
 message('Check Downloads for your encrypted copy.');
}

// Only opaque references are stored. Never queue a bill or replay a write offline.
const recordActions=new Set(['Sale','Received','Customer','Supplier','Product','Archive','Expense','Paid','Opening balance','Purchase','Opening stock','Write-off','Supplier return','Sale return']);
let saving=false;
function pendingKey(){return 'at.pending.'+S.pendingScope+'.'}
function pending(){
 if(!S?.pendingScope)return '';
 const prefix=pendingKey();
 return Object.keys(localStorage).find(k=>k.startsWith(prefix))||'';
}
function showNetwork(active=true){
 let bar=$('#connection');
 if(!bar){
  bar=document.createElement('div');bar.id='connection';bar.setAttribute('role','status');main.before(bar);
 }
 bar.innerHTML='';
 if(!navigator.onLine)bar.textContent='Offline. Saving is paused. Reconnect before billing. ';
 if(!active||!S?.user)return;
 if(lastCopyError&&S.owner)bar.append(lastCopyError+' ');
 try{
  if(saving)bar.append('Saving… Please wait.');
  else if(pending())bar.innerHTML+='An earlier save needs checking. '+btn('Check save','Resolve');
 }catch{bar.textContent='Browser storage unavailable. Allow site data to save safely.'}
}
async function saveRecord(d){
 if(saving||pending())throw Error('Check the previous save before entering another record.');
 if(!navigator.onLine)throw Error('Offline. Nothing sent.');
 const key=pendingKey()+d.request;
 localStorage.setItem(key,'1');
 saving=true;showNetwork();
 try{
  const x=await api(d);
  if(x.receipt===undefined)throw Error('Check save before retrying.');
  if(d.action==='Sale')cart=[];
  modal.close();
  await refresh().catch(e=>{e.refreshFailure=true;throw e});
  if(!S?.user||!key.startsWith(pendingKey()))throw Error('Sign in to check the save.');
  localStorage.removeItem(key);
  return x;
 }catch(e){
  if(e.rejected&& !e.refreshFailure)localStorage.removeItem(key);
  else if(S?.user){modal.close();message('Use Check save before retrying.')}
  throw e;
 }finally{saving=false;showNetwork()}
}
async function resolveRecord(){
 const key=pending();
 if(!key||saving)return;
 saving=true;showNetwork();
 try{
  const result=await api({action:'Resolve',request:key.slice(pendingKey().length)});
  if(typeof result.saved!=='boolean')throw Error('Could not verify. Try again.');
  cart=[];modal.close();page='History';
  await refresh();
  if(!S?.user||!key.startsWith(pendingKey()))return;
  localStorage.removeItem(key);
  popup(result.saved?'Saved successfully':'Not saved',result.saved?
   '<p>Do not enter it again.</p>'+(result.receipt?btn('View receipt #'+result.receipt,'receipt',result.receipt):''):
   '<p>The earlier request cannot be processed now. You can enter it again.</p>');
 }finally{saving=false;showNetwork()}
}

// Per-browser encrypted history. Store only a non-exportable, encrypt-only key.
let vaultPromise,backupQueue=Promise.resolve(),lastCopyError='';
function vault(){
 if(!vaultPromise)vaultPromise=new Promise((resolve,reject)=>{
  const open=indexedDB.open('at-device-backups',1);
  open.onupgradeneeded=()=>open.result.createObjectStore('copies');
  open.onerror=()=>reject(open.error);
  open.onsuccess=()=>resolve(open.result);
 });
 return vaultPromise;
}
async function deviceStore(operation){
 const db=await vault();
 return new Promise((resolve,reject)=>{
  const tx=db.transaction('copies','readwrite');
  tx.onabort=()=>reject(tx.error);
  const request=operation(tx.objectStore('copies'));
  tx.oncomplete=()=>resolve(request?.result);
 });
}
const configKey=s=>'key.'+s.pendingScope;
const copyPrefix=s=>'copy.'+s.pendingScope+'.';
function queueCopy(s){
 if(!s?.owner||!s.pendingScope)return;
 backupQueue=backupQueue.then(async()=>{
  const config=await deviceStore(store=>store.get(configKey(s)));
  if(!config)return;
  const key=copyPrefix(s)+s.today;
  const records=Object.fromEntries(['products','parties','batches','docs','lines','moves','sale_returns'].map(t=>[t,s[t]]));
  const bytes=new TextEncoder().encode(JSON.stringify(records));
  const hash=new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)).join('.');
  const prior=await deviceStore(store=>store.get(key));
  if(prior?.hash!==hash||prior?.version!==config.version){
   const iv=crypto.getRandomValues(new Uint8Array(12)),magic=new TextEncoder().encode('ATBK1');
   const encrypted=await crypto.subtle.encrypt({name:'AES-GCM',iv,additionalData:magic},config.key,bytes);
   const file=new Blob([magic,config.salt,iv,encrypted],{type:'application/octet-stream'});
   const item={file,hash,version:config.version,time:Date.now()};
   await deviceStore(store=>{
    const req=store.get(configKey(s));
    req.onsuccess=()=>{
     if(req.result?.version!==config.version)return;
     store.put(item,key);
     const keys=store.getAllKeys();
     keys.onsuccess=()=>keys.result.filter(k=>k.startsWith(copyPrefix(s))).sort().slice(0,-7).forEach(k=>store.delete(k));
    };
   });
  }
  lastCopyError='';
 }).catch(()=>{lastCopyError='Device backup failed. Check browser storage and download a manual copy.'});
 backupQueue.then(()=>{if(S===s){showNetwork();updateBackupPanel()}});
 return backupQueue;
}
async function updateBackupPanel(){
 const panel=$('#deviceBackup'),s=S;
 if(!panel||!s?.owner)return;
 try{
  const config=await deviceStore(store=>store.get(configKey(s)));
  const keys=await deviceStore(store=>store.getAllKeys());
  const latest=keys.filter(k=>k.startsWith(copyPrefix(s))).sort().pop();
  const entry=latest&&await deviceStore(store=>store.get(latest));
  panel.innerHTML='<h2>Backups on this device</h2><p>'+(config?'On':'Off')+
   (entry?' · Last copy '+esc(localDate(entry.time/1000)):' · No saved copies')+'</p>'+
   '<p>Keep up to seven days of encrypted copies in this browser. Copies update when you load records online. Clearing site data can erase them. Export files separately.</p>'+
   (config?btn('Stop automatic backups','StopCopies'):btn('Set up automatic backups','StartCopies'))+
   (entry?btn('Saved copies','ViewCopies'):'');
 }catch{panel.textContent='Device storage unavailable. Use Download encrypted backup.'}
 if(lastCopyError)panel.prepend(lastCopyError);
}
async function startCopies(d){
 if(!S?.owner||d.phrase.length<16||d.phrase!==d.confirm)throw Error('Enter the same passphrase twice, at least 16 characters.');
 const s=S,enc=new TextEncoder(),salt=crypto.getRandomValues(new Uint8Array(16));
 const material=await crypto.subtle.importKey('raw',enc.encode(d.phrase),'PBKDF2',false,['deriveKey']);
 const key=await crypto.subtle.deriveKey({name:'PBKDF2',salt,iterations:600000,hash:'SHA-256'},material,{name:'AES-GCM',length:256},false,['encrypt']);
 if(S!==s)return;
 await deviceStore(store=>store.put({key,salt,version:crypto.randomUUID()},configKey(s)));
 modal.close();
 await queueCopy(s);
 message(lastCopyError||'Encrypted backups enabled in this browser.');
}
async function viewCopies(recovery=false){
 const keys=await deviceStore(store=>store.getAllKeys());
 const items=keys.filter(k=>k.startsWith(recovery?'copy.':copyPrefix(S))).sort().reverse();
 popup('Saved copies','<p>Use the backup passphrase to restore a file privately on your computer.</p>'+
  (items.map((k,i)=>btn('Download '+k.slice(-10)+' · '+(i+1),'GetCopy',k)).join('')||'No saved copies.'));
}
async function copyAction(a,id){
 if(a==='ViewCopies')return viewCopies(!S?.owner);
 if(a==='GetCopy'){
  if(!id.startsWith('copy.'))return;
  const item=await deviceStore(store=>store.get(id));
  if(item)saveFile(item.file,'arsalan-'+id.slice(-10)+'.atbk');
  return;
 }
 if(!S?.owner)return;
 if(a==='StopCopies'){
  if(confirm('Stop future backups here? Existing encrypted copies will remain.')){
   await deviceStore(store=>store.delete(configKey(S)));await updateBackupPanel();
  }
  return;
 }
 popup('Set up automatic backups','<p>Use only a personal device. Choose a separate passphrase and keep it somewhere safe. Anyone using this browser can download the encrypted files during an outage. A lost passphrase cannot be recovered.</p>'+
  form('StartCopies',field('phrase','Backup passphrase (16+ characters)','password')+field('confirm','Repeat passphrase','password'),'Enable automatic backups'));
}
