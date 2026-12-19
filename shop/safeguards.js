// Only loaded by the private practice build.
const otpInput=()=>field('otp','Authenticator or recovery code (if enabled)','password','',true);
const verifyFields=()=>field('current','Your current password','password')+(S.mfa?field('otp','Fresh authenticator code','password'):'');
const localDate=seconds=>new Date(seconds*1000).toLocaleString('en-PK',{timeZone:'Asia/Karachi'});
let activityFilter={}, activityRows=[];
function securityPanel(){
 return '<section><h2>Account security</h2><p>Two-step login is '+(S.mfa?'on':'off')+'. Sessions expire after 30 minutes without server activity or 8 hours total.</p><div class="bar">'+
 (S.mfa?btn('Turn off two-step login','Disable2FA'):btn('Set up authenticator','Begin2FA'))+
 btn('Change password','Password')+btn('Signed-in devices','Devices')+'</div></section>';
}
function secureDialog(a){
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
 popup('Signed-in devices','<p>Only your sessions. Times shown in Pakistan.</p>'+table('Device|Last active|',devices.map(d=>[esc(d.device),esc(localDate(d.last_seen)),d.current?'This device':btn('Sign out','Revoke',d.device_id)])));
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
