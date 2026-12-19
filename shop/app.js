'use strict';
const $=s=>document.querySelector(s), main=$('main'), modal=$('dialog');
let S,page='Overview',cart=[],timer,from='',to='';
const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const rs=n=>'Rs '+(n/100).toLocaleString('en-PK',{minimumFractionDigits:2,maximumFractionDigits:2});
const sum=(a,f)=>a.reduce((v,x)=>v+f(x),0);
const find=(a,id)=>a.find(x=>x.id==id);
const prod=b=>find(S.products,b.product);
const party=i=>i?esc(find(S.parties,i)?.name):'Walk-in';
const due=i=>sum(S.docs.filter(d=>d.party==i),d=>d.total-d.paid);
const btn=(text,action=text,id='')=>`<button type="button" data-a="${esc(action)}" data-id="${esc(id)}">${esc(text)}</button>`;
const table=(headers,rows)=>`<div class="scroll"><table><thead><tr>${headers.split('|').map(x=>'<th>'+x+'</th>').join('')}</tr></thead><tbody>${rows.map(row=>'<tr>'+row.map(x=>'<td>'+x+'</td>').join('')+'</tr>').join('')||'<tr><td colspan="12">No records yet</td></tr>'}</tbody></table></div>`;
const cards=a=>'<div class="cards">'+a.map(([k,v])=>`<article><small>${k}</small><strong>${v}</strong></article>`).join('')+'</div>';
const field=(k,label,type='text',v='',optional=false)=>`<label ${type==='hidden'?'hidden':''}>${label}<input name="${k}" type="${type==='money'?'number':type}" value="${esc(v)}" ${optional?'':'required'} ${type==='money'?'step=".01" min="0"':type==='number'?'step="1" min="1"':''}></label>`;
const pick=(k,label,a,selected='')=>`<label>${label}<select required name="${k}">${a.map(([i,t])=>`<option value="${i}" ${String(i)===String(selected)?'selected':''}>${esc(t)}</option>`).join('')}</select></label>`;
const form=(a,html,label='Save',id='')=>`<form data-action="${a}" data-id="${id}">${html}<button>${label}</button></form>`;
const people=k=>S.parties.filter(p=>p.kind===k).map(p=>[p.id,p.name+' '+p.phone]);
const batches=()=>S.batches.filter(b=>b.qty).sort((a,b)=>a.expiry.localeCompare(b.expiry));
const lot=b=>prod(b).name+' '+prod(b).pack+' · '+b.lot+' · '+b.expiry+' · '+b.qty+' left';
const credentials=()=>field('name','Username')+field('password','Password (12–128 characters)','password');
function message(t){
 clearTimeout(timer);
 const n=$('#notice'); (modal.open?modal:document.body).append(n); n.textContent=t;
 timer=setTimeout(()=>n.textContent='',5000);
}
function popup(title,html){
 document.body.append($('#notice'));
 modal.innerHTML='<div class="bar">'+btn('Close','close')+'</div><h2>'+esc(title)+'</h2>'+html;
 modal.showModal();
}
const practiceMode=typeof document.documentElement!=='undefined' && document.documentElement.hasAttribute('data-practice');
const privatePractice=!!document.documentElement?.hasAttribute('data-private');
const secureMode=privatePractice&&document.documentElement.hasAttribute('data-secure');
let sessionTimer;
const lockChannel=secureMode&&typeof BroadcastChannel!=='undefined'?new BroadcastChannel('shop-lock'):null;
if(lockChannel)lockChannel.onmessage=()=>{if(S?.user)location.reload()};
// Private controls
function lockScreen(mode){
 const pin=secureMode&&(mode==='pin'||(!mode&&S?.trustedUntil>Date.now()/1000));
 clearTimeout(sessionTimer);
 if(secureMode)showNetwork(false);
 if(privatePractice){activityRows=[];activityFilter={}}
 S={auth:'login'};page='Overview';cart=[];accountKind='';from='';to='';
 document.body.append($('#notice'));
 modal.close();modal.innerHTML='';$('nav').innerHTML='';
 if(pin){
  main.innerHTML='<section class="login"><h1>Shop locked</h1>'+form('Unlock',pinField('pin','Six-digit PIN'),'Unlock')+
   '<p>'+btn('Forget browser and sign in','logout')+'</p></section>';
  return;
 }
 main.innerHTML='<section class="login"><h1>Sign in</h1>'+form('login',credentials()+(secureMode?otpInput():''),'Sign in')+
 '<p>'+btn('Activate account or reset password','recover')+'</p></section>';
}
const practiceKey='arsalan.practice.v1';
async function api(data){
 let history;
 if(practiceMode){
  history=JSON.parse(sessionStorage.getItem(practiceKey)||'[]');
  if(data.action!=='state'){
   if(history.length>=50)throw Error('50 practice steps completed. Reset practice to continue.');
   history.push(data);
  }
  data={history};
 }
 if(typeof navigator!=='undefined' && navigator.onLine===false)throw Error('Offline. Nothing sent. Reconnect before saving.');
 let x;
 try{
 const r=await fetch('/api',{signal:typeof AbortSignal!=='undefined'&&AbortSignal.timeout?AbortSignal.timeout(30000):undefined,method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
 x=await r.json();
 if(x&&x.error&&r.status===400)x.rejected=true;
 }catch{throw Error('Connection lost. Check History and balances before retrying.')}
 if(!x)throw Error('Unexpected response');
 if(x.error)throw Object.assign(Error(x.error),{rejected:x.rejected===true});
 if(privatePractice&&x.auth&&data.action!=='state'){
  lockScreen(x.auth);
  if(['Lock','logout'].includes(data.action))return x;
  throw Error(x.auth==='pin'?'Unlock to continue.':'Sign in again.');
 }
 if(privatePractice&&x.expires&&S?.user){
  clearTimeout(sessionTimer);
  S.expires=x.expires;
  sessionTimer=setTimeout(lockScreen,Math.max(0,x.expires*1000-Date.now()));
 }
 if(practiceMode){
  if(!x.practice)throw Error('Practice mode is unavailable');
  sessionStorage.setItem(practiceKey,JSON.stringify(history));
 }
 return x;
}
async function refresh(){
 S=await api({action:'state'});
 if(privatePractice){
  clearTimeout(sessionTimer);
  if(S.auth)return lockScreen(S.auth);
  sessionTimer=setTimeout(lockScreen,Math.max(0,S.expires*1000-Date.now()));
 }
 if(S.auth){
  page='Overview';cart=[];modal.close();$('nav').innerHTML='';
  const label=S.auth==='setup'?'Create owner account':'Sign in';
  main.innerHTML='<section class="login"><h1>'+label+'</h1>'+form(S.auth,credentials(),label)+'</section>';return;
 }
 const tabs=['Overview','Inventory','Checkout','Accounts','History',...(S.owner?['Reports']:[]),...(secureMode&&S.owner?['Activity logs']:[]),...((secureMode||S.owner&&!practiceMode)?['Settings']:[]),...(S.trustedUntil?['Lock']:[]),practiceMode?'Reset practice':'Sign out'];
 $('nav').innerHTML=tabs.map(t=>btn(t,'page',t)).join('');
 render();
 if(secureMode){showNetwork();queueCopy(S)}
 if(privatePractice&&page==='Activity logs')await showActivity();
}
function inventory(q=''){
 const a=S.products.filter(p=>[p.name,p.brand,p.category,p.barcode].join(' ').toLowerCase().includes(q.toLowerCase()));
 $('#list').innerHTML=table('Product|Brand / Category|Available|Price|Actions',a.map(p=>{
  const n=sum(batches().filter(b=>b.product===p.id&&b.expiry>S.today),b=>b.qty);
  return [esc(p.name)+' · '+esc(p.pack)+'<small>'+esc(p.barcode)+'</small>',esc(p.brand)+' / '+esc(p.category),p.archived?'Archived':n<=p.low?'<span class="warn">'+n+' · Low</span>':n,rs(p.price),S.owner?(!p.archived?btn('Add stock','Purchase',p.id):'')+btn('Edit','Product',p.id)+btn(p.archived?'Restore':'Archive','Archive',p.id):''];
 }));
}
function stock(bs){
 return table('Product|Lot|Expiry|On hand|Status',bs.map(b=>[esc(prod(b).name)+' '+esc(prod(b).pack),esc(b.lot),b.expiry,b.qty,b.expiry<=S.today?'<span class="warn">Expired</span>':b.expiry<=S.soon?'Due within 90 days':'Available']));
}
function history(ds){
 return table('Ref|Date|Type|Account|Amount|Paid|Staff|',ds.map(d=>[d.id,d.created.slice(0,16).replace('T',' '),d.kind,d.party?party(d.party):'—',rs(d.total),rs(d.paid),esc(d.staff),btn('View','receipt',d.id)]));
}
let accountKind='';
function accounts(query=''){
 const matches=S.parties.filter(p=>(!accountKind||p.kind===accountKind)&&[p.name,p.phone].join(' ').toLowerCase().includes(query.trim().toLowerCase()));
 $('#accountList').innerHTML=table('Account|Type|Phone|Balance due|',matches.map(p=>[esc(p.name),p.kind,esc(p.phone),rs(due(p.id)),btn('Ledger','ledger',p.id)+(S.owner&&!S.docs.some(d=>d.party===p.id&&d.kind==='Opening balance')?btn('Opening balance','Opening balance',p.id):'')]));
}
function render(){
 document.querySelectorAll('nav button').forEach(b=>b.classList.toggle('on',b.dataset.id===page));
 let html='<small>'+esc(S.user)+' · '+S.today+'</small><h1>'+page+'</h1>';
 const bs=batches(), active=bs.filter(b=>b.expiry>S.today);
 const sales=S.docs.filter(d=>['Sale','Sale return'].includes(d.kind)&&d.created.startsWith(S.today));
 if(page==='Overview'){
  const low=S.products.filter(p=>!p.archived&&sum(active.filter(b=>b.product===p.id),b=>b.qty)<=p.low);
  html+='<div class="bar quick">'+btn('New sale','page','Checkout')+(S.owner?btn('Add stock','Purchase')+btn('Add product','Product'):'')+btn('Collect Udhaar','Received')+btn('Farmer Udhaar','accounts','Customer')+(S.owner?btn('Suppliers','accounts','Supplier'):'')+'</div>';
  html+=cards([['Today’s net sales',rs(sum(sales,d=>d.total))],['Available packs',sum(active,b=>b.qty)],['Low stock',low.length],...(S.owner?[['Available stock at cost',rs(sum(active,b=>b.qty*b.cost))]]:[])]);
  html+='<h2>Reorder list</h2>'+ (low.map(p=>esc(p.name)+' '+esc(p.pack)).join(', ')||'No low stock')+'<h2>Expiry watch</h2>'+stock(bs.filter(b=>b.expiry<=S.soon))+'<h2>Recent activity</h2>'+history(S.docs.slice(0,8));
 }
 if(page==='Inventory'){
  html+='<div class="bar"><input id="search" placeholder="Name, brand or barcode">'+(S.owner?btn('Add product','Product')+btn('Add stock','Purchase')+btn('Opening stock','Opening stock')+btn('Write-off')+btn('Supplier return'):'')+'</div><div id="list"></div><h2>Batches</h2>'+stock(bs);
 }
 if(page==='Checkout'){
  const total=sum(cart,i=>i.qty*i.price);
  html+=active.length?'<label>Find product by name or barcode<input id="checkoutSearch" placeholder="Enter name or code"></label>'+form('cart',pick('batch','Batch · earliest expiry first',active.map(b=>[b.id,lot(b)+' · '+rs(prod(b).price)]))+field('qty','Packs','number',1),'Add to bill'):'No sellable stock. Receive a batch in Inventory first.';
  html+=table('Item|Qty|Subtotal|',cart.map((i,j)=>[esc(lot(find(S.batches,i.batch))),i.qty,rs(i.price*i.qty),btn('Remove','remove',j)]));
  if(cart.length)html+='<h2>Subtotal '+rs(total)+'</h2>'+form('Sale',pick('party','Customer',[[0,'Walk-in'],...people('Customer')])+field('discount','Discount (Rs)','money',0)+field('paid','Paid now (Rs)','money',total/100),'Complete sale');
 }
 if(page==='Accounts'){
  html+='<div class="bar">'+['Customer','Received',...(S.owner?['Supplier','Paid']:[])].map((a,i)=>btn(['Add customer','Collect payment','Add supplier','Pay supplier'][i],a)).join('')+'</div>';
  html+='<div class="bar">'+pick('accountKind','Show', [['','All accounts'],['Customer','Farmer Udhaar'],...(S.owner?[['Supplier','Suppliers']]:[])],accountKind)+'<label>Find account<input id="accountSearch" placeholder="Name or phone"></label></div><div id="accountList"></div>';
 }
 if(page==='History'){
  html+='<div class="bar"><label>Search invoices<input id="historySearch" placeholder="Invoice number, customer, product"></label>'+btn('Export transactions CSV','export','docs')+'</div><div id="historyList">'+history(S.docs)+'</div><h2>Stock movements</h2>'+table('Date|Product|Lot|Change|Reason|Staff',S.moves.map(m=>{
   const b=find(S.batches,m.batch);return [m.created.slice(0,10),esc(prod(b).name),esc(b.lot),m.delta,esc(m.reason),esc(m.staff)];
  }));
 }
 if(page==='Reports'){
  from=from||S.today.slice(0,8)+'01';to=to||S.today;
  const docs=S.docs.filter(d=>d.created.slice(0,10)>=from&&d.created.slice(0,10)<=to);
  const invoices=docs.filter(d=>['Sale','Sale return'].includes(d.kind)),rev=sum(invoices,d=>d.total);
  const cost=sum(S.lines.filter(l=>find(invoices,l.doc)),l=>l.cost*l.qty*(find(invoices,l.doc).kind==='Sale return'?-1:1));
  const exp=sum(docs.filter(d=>['Expense','Write-off'].includes(d.kind)),d=>d.total);
  html+=form('range',field('from','From','date',from)+field('to','Through','date',to),'Apply')+'<h2>Trading results</h2>'+cards([['Net sales incl. credit',rs(rev)],['Cost of goods sold',rs(cost)],['Expenses & write-offs',rs(exp)],['Operating profit',rs(rev-cost-exp)]])+'<div class="bar quick">'+btn('Record expense','Expense')+btn('Export report CSV','export','report')+'</div>'+history(docs);
 }
 if(privatePractice&&page==='Activity logs'&&S.owner){
  html+=form('filterLogs',field('actor','Username','text',activityFilter.actor||'',true)+field('date','Date','date',activityFilter.date||'',true),'Filter')+'<section id="activity">Loading…</section>';
 }
 if(secureMode&&page==='Settings')html+=securityPanel();
 if(page==='Settings'&&S.owner)html+='<section><h2>Staff</h2>'+btn('Create cashier','Staff')+btn('Reset cashier password','Reset')+'<p>'+S.staff.map(x=>esc(x.name)).join(', ')+'</p>'+(privatePractice?'<p>Practice records are saved to a daily snapshot after each change. Owners can also download a private copy.</p>'+btn('Download encrypted backup','download'):S.cloud?'<p>Manage online backups through your database provider.</p>':'<h2>Database backups</h2><p>A snapshot is saved on first authenticated use each day. Keep another copy on a separate drive.</p>'+btn('Back up now','Backup'))+'</section>';
 if(secureMode&&page==='Settings'&&S.owner)html+='<section id="deviceBackup">Checking device storage…</section>';
 main.innerHTML=html;
 if(secureMode&&page==='Settings'&&S.owner)updateBackupPanel();
 if(page==='Accounts'){
  accounts();
  $('#accountSearch').oninput=e=>accounts(e.target.value);
  $('[name=accountKind]').onchange=e=>{accountKind=e.target.value;accounts($('#accountSearch').value)};
 }
 if(page==='Inventory'){inventory();$('#search').oninput=e=>inventory(e.target.value)}
 if(page==='Checkout'&&$('#checkoutSearch')){
  $('#checkoutSearch').oninput=e=>{
   const q=e.target.value.toLowerCase().trim();
   const matches=active.filter(b=>{const p=prod(b);return [p.name,p.brand,p.barcode,p.pack,b.lot].join(' ').toLowerCase().includes(q)});
   $('[name=batch]').innerHTML=matches.map(b=>'<option value="'+b.id+'">'+esc(lot(b)+' · '+rs(prod(b).price))+'</option>').join('');
  };
  $('#checkoutSearch').onkeydown=e=>{if(e.key==='Enter'){e.preventDefault();$('[name=qty]').focus()}};
  if($('[name=discount]')){
   $('[name=discount]').oninput=e=>{$('[name=paid]').value=Math.max(0,sum(cart,i=>i.qty*i.price)/100-Number(e.target.value)).toFixed(2)};
  }
 }
 if(page==='History')$('#historySearch').oninput=e=>{
  const q=e.target.value.toLowerCase().trim();
  $('#historyList').innerHTML=history(S.docs.filter(d=>[d.id,d.kind,party(d.party),d.note,...S.lines.filter(l=>l.doc===d.id).map(l=>l.label)].join(' ').toLowerCase().includes(q)));
 };
}
function returnValue(line,n){
 const doc=find(S.docs,line.doc);
 const siblings=S.lines.filter(l=>l.doc===doc.id).sort((a,b)=>a.id-b.id);
 const gross=sum(siblings,l=>l.qty*l.price);
 const before=sum(siblings.filter(l=>l.id<line.id),l=>l.qty*l.price);
 const prior=sum(S.sale_returns.filter(r=>r.sale_line===line.id),r=>r.qty);
 const net=gross?Number(BigInt(doc.total)*BigInt(before+line.qty*line.price)/BigInt(gross)-BigInt(doc.total)*BigInt(before)/BigInt(gross)):0;
 return Number(BigInt(net)*BigInt(prior+n)/BigInt(line.qty)-BigInt(net)*BigInt(prior)/BigInt(line.qty));
}
function receipt(id){
 const d=find(S.docs,id), lines=S.lines.filter(l=>l.doc===d.id);
 popup('Arsalan Traders · '+d.kind+' #'+id,'<p>'+d.created.slice(0,16).replace('T',' ')+' · '+esc(d.staff)+' · '+party(d.party)+'</p>'+esc(d.note)+(lines.length?table('Product|Lot|Qty|Unit price|Total',lines.map(l=>[esc(l.label),esc(find(S.batches,l.batch).lot),l.qty,rs(l.price),rs(l.price*l.qty)])):'')+(d.kind==='Sale'?'<p>Discount '+rs(sum(lines,l=>l.qty*l.price)-d.total)+'</p>':'')+'<h2>'+ (d.kind==='Opening stock'?'Opening stock value ':'Total ')+rs(d.total)+'</h2>'+ (d.kind==='Opening stock'?'': '<p>Paid '+rs(d.paid)+' · Balance change '+rs(d.total-d.paid)+'</p>')+btn('Print','print')+(S.owner&&d.kind==='Sale'?'<section class="no-print"><h2>Customer returns</h2>'+table('Product|Remaining returnable|',lines.map(l=>{
 const remaining=l.qty-sum(S.sale_returns.filter(r=>r.sale_line===l.id),r=>r.qty);
 return [esc(l.label),remaining,remaining?btn('Return item','Sale return',l.id):'Returned'];
 }))+'</section>':''));

}
function editor(a,id){
 let f='';
 if(a==='Product'){
 const p=find(S.products,id)||{};
 f=field('name','Product name','text',p.name)+field('brand','Brand / manufacturer','text',p.brand,true)+field('category','Category','text',p.category)+field('pack','Pack size','text',p.pack)+field('barcode','Barcode','text',p.barcode,true)+field('price','Sale price (Rs)','money',p.price==null?'':p.price/100)+field('low','Reorder at','number',p.low??10);
 }
 if(a==='Purchase'||a==='Opening stock'){
 if(a==='Purchase'&&!people('Supplier').length)throw Error('Add a supplier under Accounts first');
 if(!S.products.some(p=>!p.archived))throw Error('Add a product first');
 f=pick('product','Product',S.products.filter(p=>!p.archived).map(p=>[p.id,p.name+' '+p.pack]),id)+(a==='Purchase'?pick('party','Supplier',people('Supplier')):'')+field('lot','Batch number')+field('expiry','Expiry','date')+field('qty','Packs','number')+field('cost','Unit cost (Rs)','money')+(a==='Purchase'?field('paid','Paid now (Rs)','money'):'')+field('note','Invoice / count reference','text','',true);
 }
 if(a==='Opening balance')f=pick('party','Account',S.parties.map(p=>[p.id,p.kind+' · '+p.name]),id)+field('amount','Existing amount due (Rs)','money')+field('note','Reference / as-of date');
 if(a==='Sale return'){
  const l=find(S.lines,id),d=find(S.docs,l.doc),remaining=l.qty-sum(S.sale_returns.filter(r=>r.sale_line===l.id),r=>r.qty);
  modal.close();
  f=field('line','Original sale line','hidden',l.id)+field('qty','Quantity to return','number',1)+pick('restock','Stock condition',[['yes','Unopened, unexpired and sellable'],['no','Not sellable — do not restock']])+field('refund','Cash paid back (Rs)','money',returnValue(l,1)/100)+field('note','Return reason')+'<p id="returnSummary"></p>';
  popup('Return '+l.label,form(a,f,'Record return',id));
  const qty=$('[name=qty]');qty.max=remaining;
  function update(){const n=Number(qty.value);if(n>0&&n<=remaining&&Number.isInteger(n)){
   const amount=returnValue(l,n);$('#returnSummary').textContent='Return value '+rs(amount)+' • cash refund plus credit reduction must equal this value.';
   $('[name=refund]').value=(amount/100).toFixed(2);
  }}qty.oninput=update;update();return;
 }
 if(['Customer','Supplier'].includes(a))f=field('name','Name')+field('phone','Phone','tel','',true);
 if(['Received','Paid'].includes(a))f=pick('party','Account',people(a==='Paid'?'Supplier':'Customer'))+field('amount','Payment (Rs)','money');
 if(a==='Expense')f=field('note','Description')+field('amount','Amount (Rs)','money');
 if(a==='Staff'||a==='Reset')f=credentials()+(secureMode?verifyFields():'');
 if(['Write-off','Supplier return'].includes(a))f=pick('batch','Batch',batches().map(b=>[b.id,lot(b)]))+field('qty','Packs','number')+field('note','Reason')+(a==='Supplier return'?field('refund','Cash refunded (Rs)','money',0):'');
 popup(a==='Purchase'?'Add stock':a,form(a,f,'Save',id));
}
async function submit(d){
 if(d.action==='recover'||d.action==='Password'){
  if(d.password!==d.confirm)throw Error('Passwords differ');
  delete d.confirm;
 }
 if(secureMode&&d.action==='StartCopies')return startCopies(d);
 if(secureMode&&d.action==='Trust'){
  if(d.pin!==d.repeat)throw Error('PINs differ.');
  delete d.repeat;
 }
 if(privatePractice&&d.action==='download')return secureBackup(d);
 if(privatePractice&&d.action==='filterLogs'){activityFilter={actor:d.actor,date:d.date};return showActivity()}
 if(secureMode&&recordActions.has(d.action)){
  const saved=await saveRecord(d);
  if(saved.receipt)receipt(saved.receipt);else message('Saved');
  return;
 }
 const x=await api(d);
 if(lockChannel&&['Lock','logout','login','recover','Password','Disable2FA','Trust','Confirm2FA'].includes(d.action))lockChannel.postMessage('refresh');
 if(secureMode&&x.auth)return;
 if(privatePractice&&x.matrix)return enrollment(x);
 if(privatePractice&&x.rescue){
  S.mfa=true;render();
  popup('Save this one-time recovery code','<p>Keep this in a password manager. It is shown once. Using it with your password turns off two-step login. Other devices have been signed out.</p><code class="key">'+esc(x.rescue)+'</code>');
  return;
 }
 if(privatePractice && (x.auth||x.changed||d.action==='logout')){
  lockScreen();
  if(x.changed)message('Security updated. Sign in again.');
  return;
 }
 modal.close();
 if(d.action==='Sale')cart=[];
 await refresh();
 if(x.receipt)receipt(x.receipt);
 else if(x.file)message('Saved in ArsalanTraders / '+x.file);
 else if(!S.auth)message('Saved');
}
function exportDocs(kind){
 const docs=kind==='report'?S.docs.filter(d=>d.created.slice(0,10)>=from&&d.created.slice(0,10)<=to):S.docs;
 const csvCell=v=>{let t=String(v??'');if(/^[=+@-]|^[\t\r]/.test(t)&&typeof v!=='number')t="'"+t;return '"'+t.replace(/"/g,'""')+'"'};
 const rows=[['ID','Date','Type','Account','Reference','Amount PKR','Paid PKR','Staff'],...docs.map(d=>[d.id,d.created,d.kind,find(S.parties,d.party)?.name||'',d.note,d.total/100,d.paid/100,d.staff])];
 const url=URL.createObjectURL(new Blob(['\ufeff'+rows.map(r=>r.map(csvCell).join(',')).join('\r\n')],{type:'text/csv;charset=utf-8'}));
 const a=document.createElement('a');a.href=url;a.download='arsalan-'+kind+'-'+S.today+'.csv';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
}
document.onclick=async e=>{
 const b=e.target.closest('[data-a]');if(!b)return;
 const {a,id}=b.dataset;
 try{
 if(secureMode){
  if(['ViewCopies','GetCopy','StopCopies','StartCopies'].includes(a))return await copyAction(a,id);
  if(a==='Resolve')return await resolveRecord();
  if(a==='Lock'||a==='logout')return await submit({action:a});
  if(secureDialog(a))return;
  if(a==='Devices')return await showDevices();
  if(a==='Revoke'){
   if(confirm('Sign out this device?')){await api({action:a,id});await showDevices()}
   return;
  }
  if(a==='older')return await showActivity(true);
  if(a==='auditExport')return auditExport();
 }
 if(a==='recover'&&privatePractice){
  return popup('Set owner password','<p>Use the 15-minute code from your private Neon SQL Editor. Cashiers should contact an owner.</p>'+
   form('recover',field('name','Username')+field('code','One-time code','password')+(secureMode?otpInput():'')+
   field('password','New password (12–128 characters)','password')+
   field('confirm','Repeat password','password'),'Set password'));
 }
 if(a==='page'&&id==='Reset practice'){
  if(!confirm('Reset all practice entries in this tab?'))return;
  sessionStorage.removeItem(practiceKey);location.reload();return;
 }
 if(a==='accounts'){accountKind=id;page='Accounts';return await refresh()}
 if(a==='page'){accountKind='';if(id==='Lock')return await submit({action:'Lock'});
 if(id==='Sign out'){
  if(S.trustedUntil&&!confirm('Sign out and remove PIN access? Use Lock to keep it.'))return;
  return await submit({action:'logout'});
 }page=id;return await refresh()}
 if(a==='close'){modal.close();modal.innerHTML='';return}
 if(a==='print')return window.print();
 if(a==='receipt')return receipt(id);
 if(a==='ledger')return popup(find(S.parties,id).name,history(S.docs.filter(d=>d.party==id)));
 if(a==='remove'){cart.splice(+id,1);return render()}
 if(a==='download'&&privatePractice&&S.owner){
  return popup('Encrypted backup','<p>Use a separate passphrase of 16 or more characters. Store it safely. A lost passphrase cannot be recovered.</p>'+
   form('download',field('phrase','Backup passphrase','password')+field('confirm','Repeat passphrase','password'),'Download'));
 }
 if(a==='export')return exportDocs(id);
 if(a==='Archive'&&!confirm('Change the archive status of this product?'))return;
 if(a==='Archive'||a==='Backup')return await submit({action:a,id,request:crypto.randomUUID()});
 editor(a,id);
 }catch(err){message(err.message)}
};
document.onsubmit=async e=>{
 e.preventDefault();const f=e.target;
 const d=Object.fromEntries(new FormData(f));d.action=f.dataset.action;d.id=f.dataset.id;
 if(d.action==='cart'){
 const b=find(S.batches,d.batch);
 if(!b)return message('Select a product first');
 if(+d.qty+sum(cart.filter(i=>i.batch===b.id),i=>i.qty)>b.qty)return message('Insufficient stock');
 cart.push({batch:b.id,qty:+d.qty,price:prod(b).price});return render();
 }
 if(d.action==='range'){from=d.from;to=d.to;return render()}
 if(d.action==='Sale'){d.items=cart;if(d.party==='0')d.party=''}
 f.dataset.request ||= crypto.randomUUID();d.request=f.dataset.request;
 const button=f.querySelector('button');button.disabled=true;
 try{await submit(d)}catch(err){message(err.message)}finally{button.disabled=false}
};
if(privatePractice){
 sessionStorage.removeItem(practiceKey);
 modal.addEventListener('close',()=>{if(!modal.open)modal.innerHTML=''});
 window.addEventListener('pageshow',e=>{if(e.persisted)location.reload()});
 document.addEventListener('visibilitychange',()=>{
  if(!document.hidden&&S?.expires){
   if(Date.now()>=S.expires*1000)return lockScreen();
   if(secureMode)api({action:'status'}).then(x=>{if(x.user!==S?.user)location.reload()}).catch(()=>{if(S?.user)lockScreen()});
  }
 });
}
if(secureMode){
 window.addEventListener('offline',()=>showNetwork());
 window.addEventListener('online',()=>{showNetwork();if(!S)location.reload()});
 window.addEventListener('storage',()=>showNetwork());
 showNetwork();
}
refresh().catch(e=>{
 if(secureMode&&!S)main.innerHTML='<section><h1>Could not load records</h1>'+btn('Download saved copies','ViewCopies')+'</section>';
 message(e.message);
});
