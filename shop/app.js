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
const field=(k,label,type='text',v='',optional=false)=>`<label>${label}<input name="${k}" type="${type==='money'?'number':type}" value="${esc(v)}" ${optional?'':'required'} ${type==='money'?'step=".01" min="0"':type==='number'?'step="1" min="1"':''}></label>`;
const pick=(k,label,a)=>`<label>${label}<select required name="${k}">${a.map(([i,t])=>`<option value="${i}">${esc(t)}</option>`).join('')}</select></label>`;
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
async function api(data){
 const r=await fetch('/api',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
 const x=await r.json();
 if(x.error)throw Error(x.error);
 return x;
}
async function refresh(){
 S=await api({action:'state'});
 if(S.auth){
  page='Overview';cart=[];modal.close();$('nav').innerHTML='';
  const label=S.auth==='setup'?'Create owner account':'Sign in';
  main.innerHTML='<section class="login"><h1>'+label+'</h1>'+form(S.auth,credentials(),label)+'</section>';return;
 }
 const tabs=['Overview','Inventory','Checkout','Accounts','History',...(S.owner?['Reports','Settings']:[]),'Sign out'];
 $('nav').innerHTML=tabs.map(t=>btn(t,'page',t)).join('');
 render();
}
function inventory(q=''){
 const a=S.products.filter(p=>[p.name,p.brand,p.category,p.barcode].join(' ').toLowerCase().includes(q.toLowerCase()));
 $('#list').innerHTML=table('Product|Brand / Category|Available|Price|Actions',a.map(p=>{
  const n=sum(batches().filter(b=>b.product===p.id&&b.expiry>S.today),b=>b.qty);
  return [esc(p.name)+' · '+esc(p.pack)+'<small>'+esc(p.barcode)+'</small>',esc(p.brand)+' / '+esc(p.category),p.archived?'Archived':n<=p.low?'<span class="warn">'+n+' · Low</span>':n,rs(p.price),S.owner?btn('Edit','Product',p.id)+btn(p.archived?'Restore':'Archive','Archive',p.id):''];
 }));
}
function stock(bs){
 return table('Product|Lot|Expiry|On hand|Status',bs.map(b=>[esc(prod(b).name)+' '+esc(prod(b).pack),esc(b.lot),b.expiry,b.qty,b.expiry<=S.today?'<span class="warn">Expired</span>':b.expiry<=S.soon?'Due within 90 days':'Available']));
}
function history(ds){
 return table('Ref|Date|Type|Account|Amount|Paid|Staff|',ds.map(d=>[d.id,d.created.slice(0,16).replace('T',' '),d.kind,d.party?party(d.party):'—',rs(d.total),rs(d.paid),esc(d.staff),btn('View','receipt',d.id)]));
}
function render(){
 document.querySelectorAll('nav button').forEach(b=>b.classList.toggle('on',b.dataset.id===page));
 let html='<small>'+esc(S.user)+' · '+S.today+'</small><h1>'+page+'</h1>';
 const bs=batches(), active=bs.filter(b=>b.expiry>S.today);
 const sales=S.docs.filter(d=>d.kind==='Sale'&&d.created.startsWith(S.today));
 if(page==='Overview'){
  const low=S.products.filter(p=>!p.archived&&sum(active.filter(b=>b.product===p.id),b=>b.qty)<=p.low);
  html+=cards([['Today’s sales',rs(sum(sales,d=>d.total))],['Available packs',sum(active,b=>b.qty)],['Low stock',low.length],...(S.owner?[['Available stock at cost',rs(sum(active,b=>b.qty*b.cost))]]:[])]);
  html+='<h2>Reorder list</h2>'+ (low.map(p=>esc(p.name)+' '+esc(p.pack)).join(', ')||'No low stock')+'<h2>Expiry watch</h2>'+stock(bs.filter(b=>b.expiry<=S.soon))+'<h2>Recent activity</h2>'+history(S.docs.slice(0,8));
 }
 if(page==='Inventory'){
  html+='<div class="bar"><input id="search" placeholder="Name, brand or barcode">'+(S.owner?btn('Add product','Product')+btn('Receive stock','Purchase')+btn('Write-off')+btn('Supplier return'):'')+'</div><div id="list"></div><h2>Batches</h2>'+stock(bs);
 }
 if(page==='Checkout'){
  const total=sum(cart,i=>i.qty*i.price);
  html+=active.length?form('cart',pick('batch','Batch · earliest expiry first',active.map(b=>[b.id,lot(b)+' · '+rs(prod(b).price)]))+field('qty','Packs','number',1),'Add to bill'):'No sellable stock. Receive a batch in Inventory first.';
  html+=table('Item|Qty|Subtotal|',cart.map((i,j)=>[esc(lot(find(S.batches,i.batch))),i.qty,rs(i.price*i.qty),btn('Remove','remove',j)]));
  if(cart.length)html+='<h2>Subtotal '+rs(total)+'</h2>'+form('Sale',pick('party','Customer',[[0,'Walk-in'],...people('Customer')])+field('discount','Discount (Rs)','money',0)+field('paid','Paid now (Rs)','money',total/100),'Complete sale');
 }
 if(page==='Accounts'){
  html+='<div class="bar">'+['Customer','Received',...(S.owner?['Supplier','Paid']:[])].map((a,i)=>btn(['Add customer','Collect payment','Add supplier','Pay supplier'][i],a)).join('')+'</div>';
  html+=table('Account|Type|Phone|Balance due|',S.parties.map(p=>[esc(p.name),p.kind,esc(p.phone),rs(due(p.id)),btn('Ledger','ledger',p.id)]));
 }
 if(page==='History'){
  html+=history(S.docs)+'<h2>Stock movements</h2>'+table('Date|Product|Lot|Change|Reason|Staff',S.moves.map(m=>{
   const b=find(S.batches,m.batch);return [m.created.slice(0,10),esc(prod(b).name),esc(b.lot),m.delta,esc(m.reason),esc(m.staff)];
  }));
 }
 if(page==='Reports'){
  from=from||S.today.slice(0,8)+'01';to=to||S.today;
  const docs=S.docs.filter(d=>d.created.slice(0,10)>=from&&d.created.slice(0,10)<=to);
  const invoices=docs.filter(d=>d.kind==='Sale'),rev=sum(invoices,d=>d.total);
  const cost=sum(S.lines.filter(l=>find(invoices,l.doc)),l=>l.cost*l.qty);
  const exp=sum(docs.filter(d=>['Expense','Write-off'].includes(d.kind)),d=>d.total);
  html+=form('range',field('from','From','date',from)+field('to','Through','date',to),'Apply')+'<h2>Trading results</h2>'+cards([['Sales incl. credit',rs(rev)],['Cost of goods sold',rs(cost)],['Expenses & write-offs',rs(exp)],['Operating profit',rs(rev-cost-exp)]])+'<h2>'+btn('Record expense','Expense')+'</h2>'+history(docs);
 }
 if(page==='Settings')html+='<section><h2>Staff</h2>'+btn('Create cashier','Staff')+btn('Reset cashier password','Reset')+'<p>'+S.staff.map(x=>esc(x.name)).join(', ')+'</p>'+'<h2>Database backups</h2><p>A snapshot is saved on first authenticated use each day. Keep another copy on a separate drive.</p>'+btn('Back up now','Backup')+'</section>';
 main.innerHTML=html;
 if(page==='Inventory'){inventory();$('#search').oninput=e=>inventory(e.target.value)}
}
function receipt(id){
 const d=find(S.docs,id), lines=S.lines.filter(l=>l.doc===d.id);
 popup('Arsalan Traders · '+d.kind+' #'+id,'<p>'+d.created.slice(0,16).replace('T',' ')+' · '+esc(d.staff)+' · '+party(d.party)+'</p>'+esc(d.note)+(lines.length?table('Product|Lot|Qty|Unit price|Total',lines.map(l=>[esc(l.label),esc(find(S.batches,l.batch).lot),l.qty,rs(l.price),rs(l.price*l.qty)])):'')+(d.kind==='Sale'?'<p>Discount '+rs(sum(lines,l=>l.qty*l.price)-d.total)+'</p>':'')+'<h2>Total '+rs(d.total)+'</h2><p>Paid '+rs(d.paid)+' · Balance change '+rs(d.total-d.paid)+'</p>'+btn('Print','print'));
}
function editor(a,id){
 let f='';
 if(a==='Product'){
 const p=find(S.products,id)||{};
 f=field('name','Product name','text',p.name)+field('brand','Brand / manufacturer','text',p.brand,true)+field('category','Category','text',p.category)+field('pack','Pack size','text',p.pack)+field('barcode','Barcode','text',p.barcode,true)+field('price','Sale price (Rs)','money',p.price==null?'':p.price/100)+field('low','Reorder at','number',p.low??10);
 }
 if(a==='Purchase'){
 if(!people('Supplier').length)throw Error('Add a supplier under Accounts first');
 if(!S.products.some(p=>!p.archived))throw Error('Add a product first');
 f=pick('product','Product',S.products.filter(p=>!p.archived).map(p=>[p.id,p.name+' '+p.pack]))+pick('party','Supplier',people('Supplier'))+field('lot','Batch number')+field('expiry','Expiry','date')+field('qty','Packs','number')+field('cost','Unit cost (Rs)','money')+field('paid','Paid now (Rs)','money')+field('note','Invoice reference','text','',true);
 }
 if(['Customer','Supplier'].includes(a))f=field('name','Name')+field('phone','Phone','tel','',true);
 if(['Received','Paid'].includes(a))f=pick('party','Account',people(a==='Paid'?'Supplier':'Customer'))+field('amount','Payment (Rs)','money');
 if(a==='Expense')f=field('note','Description')+field('amount','Amount (Rs)','money');
 if(a==='Staff'||a==='Reset')f=credentials();
 if(['Write-off','Supplier return'].includes(a))f=pick('batch','Batch',batches().map(b=>[b.id,lot(b)]))+field('qty','Packs','number')+field('note','Reason')+(a==='Supplier return'?field('refund','Cash refunded (Rs)','money',0):'');
 popup(a,form(a,f,'Save',id));
}
async function submit(d){
 const x=await api(d);
 modal.close();
 if(d.action==='Sale')cart=[];
 await refresh();
 if(x.receipt)receipt(x.receipt);
 else if(x.file)message('Saved in ArsalanTraders / '+x.file);
 else if(!S.auth)message('Saved');
}
document.onclick=async e=>{
 const b=e.target.closest('[data-a]');if(!b)return;
 const {a,id}=b.dataset;
 try{
 if(a==='page'){if(id==='Sign out')return await submit({action:'logout'});page=id;return await refresh()}
 if(a==='close')return modal.close();
 if(a==='print')return window.print();
 if(a==='receipt')return receipt(id);
 if(a==='ledger')return popup(find(S.parties,id).name,history(S.docs.filter(d=>d.party==id)));
 if(a==='remove'){cart.splice(+id,1);return render()}
 if(a==='Archive'||a==='Backup')return await submit({action:a,id});
 editor(a,id);
 }catch(err){message(err.message)}
};
document.onsubmit=async e=>{
 e.preventDefault();const f=e.target;
 const d=Object.fromEntries(new FormData(f));d.action=f.dataset.action;d.id=f.dataset.id;
 if(d.action==='cart'){
 const b=find(S.batches,d.batch);
 if(+d.qty+sum(cart.filter(i=>i.batch===b.id),i=>i.qty)>b.qty)return message('Insufficient stock');
 cart.push({batch:b.id,qty:+d.qty,price:prod(b).price});return render();
 }
 if(d.action==='range'){from=d.from;to=d.to;return render()}
 if(d.action==='Sale'){d.items=cart;if(d.party==='0')d.party=''}
 f.dataset.request ||= crypto.randomUUID();d.request=f.dataset.request;
 const button=f.querySelector('button');button.disabled=true;
 try{await submit(d)}catch(err){message(err.message)}finally{button.disabled=false}
};
refresh().catch(e=>message(e.message));
