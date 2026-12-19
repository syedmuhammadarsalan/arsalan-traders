// Render and calculation smoke tests. Run: node test_ui.cjs
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const nodes=new Map();
const document={querySelector:s=>{
 if(!nodes.has(s))nodes.set(s,{innerHTML:'',classList:{toggle(){}},showModal(){},close(){}});
 return nodes.get(s);
},querySelectorAll:()=>[],body:{append(){}}};
const ctx=vm.createContext({document,console});
vm.runInContext(fs.readFileSync(__dirname+'/app.js','utf8').replace(/refresh\(\)\.catch\(e=>message\(e.message\)\);\s*$/,''),ctx);
vm.runInContext(`
S={owner:true,user:'owner',today:'2026-12-19',soon:'2027-03-19',staff:[],
products:[{id:1,name:'Test',brand:'Brand',category:'Type',barcode:'123',pack:'1L',price:50000,low:3,archived:0}],
batches:[{id:1,product:1,qty:7,cost:30000,lot:'L01',expiry:'2027-12-01'}],
parties:[{id:1,kind:'Customer',name:'Farmer',phone:''}],
docs:[{id:1,kind:'Sale',total:140000,paid:100000,party:1,note:'',created:'2026-12-19T12:00:00',staff:'owner'}],
lines:[{id:1,doc:1,batch:1,qty:2,price:50000,cost:30000,label:'Test'},{id:2,doc:1,batch:1,qty:1,price:50000,cost:30000,label:'Test'}],moves:[],sale_returns:[]};
`,ctx);
for(const page of ['Overview','Inventory','Checkout','Accounts','History','Reports','Settings']){
 vm.runInContext('page='+JSON.stringify(page)+';render()',ctx);
 assert.match(nodes.get('main').innerHTML,new RegExp(page));
}
vm.runInContext("page='Inventory';render()",ctx);
assert.match(nodes.get('main').innerHTML,/Add stock/);
assert.match(nodes.get('#list').innerHTML,/Add stock/);
assert.equal(vm.runInContext('returnValue(S.lines[0],1)',ctx),46666);
vm.runInContext('S.sale_returns.push({sale_line:1,qty:1});',ctx);
assert.equal(vm.runInContext('returnValue(S.lines[0],1)',ctx),46667);
assert.equal(vm.runInContext('returnValue(S.lines[1],1)',ctx),46667);
vm.runInContext('S.owner=false;page="Overview";render()',ctx);
assert.doesNotMatch(nodes.get('main').innerHTML,/Add stock/);
console.log('UI render and return calculation smoke tests passed');
vm.runInContext("S.owner=true;S.cloud=true;page='Settings';render()",ctx);
assert.doesNotMatch(nodes.get('main').innerHTML,/Back up now/);
vm.runInContext("S.parties.push({id:2,kind:'Supplier',name:'Vendor',phone:'12345'});accountKind='Customer';accounts('farm')",ctx);
assert.match(nodes.get('#accountList').innerHTML,/Farmer/);
assert.doesNotMatch(nodes.get('#accountList').innerHTML,/Vendor/);
vm.runInContext("accountKind='Supplier';accounts('234')",ctx);
assert.match(nodes.get('#accountList').innerHTML,/Vendor/);
assert.doesNotMatch(nodes.get('#accountList').innerHTML,/Farmer/);
