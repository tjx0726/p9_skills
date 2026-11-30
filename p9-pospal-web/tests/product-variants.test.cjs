'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {spawnSync} = require('node:child_process');
const variants = require('../scripts/product-variants.cjs');
const fixture = require('./product-variants-fixtures.json');

class FakeApi {
  constructor(job) {
    this.job = structuredClone(job); this.products = new Map(job.sources.map(s => [s.product.id,structuredClone(s.product)]));
    this.writes = []; this.nextId = 9000; this.newUids = new Map(); this.failAfterWrite = null; this.corruptMemberBinding = false;
  }
  async confirmStore() { return {userId:this.job.scope.operationUserId}; }
  envelope(p) { return {successed:true,product:structuredClone(p),caseproductItems:[],moreSpecProducts:[...this.products.values()].filter(x => x.attribute5 === p.attribute5 && x.userId === p.userId && x.id !== p.id).map(x => ({productId:x.id,barcode:x.barcode}))}; }
  matches(form) { return [...this.products.values()].filter(p => p.userId === form.userId && p.enable === form.enable && (p.barcode.includes(form.keyword) || p.productExtBarcodes.some(x => x.extBarcode.includes(form.keyword)))); }
  nativeTiers(rows) { return rows.map((t,n) => ({categoryUid:this.corruptMemberBinding?'0':t.categoryUid??'0',customerUid:t.customerUid??'0',price:Number(t.price),salable:t.salable,id:String(n+7000),customerUserId:'100'})); }
  async post(route,form) {
    if (route === '/Account/LoadSubStoresWithGradeDDLJson') return {successed:true,stores:this.job.scope.storeIds.map(id => ({id}))};
    if (route === '/Product/FindProduct') return this.envelope(this.products.get(String(form.productId)));
    if (route === '/Product/LoadProductSummary') return {successed:true,totalRecord:this.matches(form).length};
    if (route === '/Product/LoadProductsByPage') return {successed:true,contentView:this.matches(form).slice((form.pageIndex-1)*100,form.pageIndex*100).map(p => `<tr data="${p.id}" data-uid="${p.uid}"></tr>`).join('')};
    assert.ok(['/Product/SaveProducts','/Product/CopyNewProductsToStores'].includes(route),'Unexpected route');
    this.writes.push([route,structuredClone(form)]); const store = form.userId ?? this.job.scope.operationUserId;
    for (const row of JSON.parse(form.productsJson)) {
      if (row.id !== '0') { this.products.get(row.id).customerPrices = this.nativeTiers(row.customerPrices); continue; }
      const spec = this.job.specifications.find(s => s.barcode === row.barcode);
      const source = [...this.products.values()].find(p => p.userId === store && p.uid === spec.sourceUid), product = structuredClone(source);
      if (!this.newUids.has(row.barcode)) this.newUids.set(row.barcode,String(9007199254790000n+BigInt(this.newUids.size)));
      for (const [key,value] of Object.entries(row)) if (!['id','userId','productUnitExchangeList','productCommonAttribute'].includes(key)) product[key] = structuredClone(value);
      Object.assign(product,{id:String(++this.nextId),userId:store,uid:this.newUids.get(row.barcode),supplierRangeList:[{fromProductDefault:true}],customerPrices:this.nativeTiers(row.customerPrices),productCommonAttribute:{...structuredClone(row.productCommonAttribute),brandTxtUid:''}});
      for (const key of ['sellPrice','customerPrice','sellPrice2']) product[key] = Number(product[key]); this.products.set(product.id,product);
    }
    if (this.failAfterWrite === this.writes.length) throw new Error('Synthetic timeout after successful write'); return {successed:true};
  }
}
function setup(t) {
  const job = structuredClone(fixture.job), plan = variants.preparePlan(job), api = new FakeApi(job);
  const dir = fs.mkdtempSync(path.join(os.tmpdir(),'p9-variant-test-')); t.after(() => fs.rmSync(dir,{recursive:true,force:true}));
  return {job,plan,api,dir,journal:path.join(dir,'journal.json')};
}
test('shared plan preserves zero stock, defaults, target costs, units and exact identifiers',t => {
  const {plan} = setup(t); assert.deepEqual(plan.actions.map(a => a.route),fixture.expected.writeRoutes);
  for (const action of plan.actions) for (const p of action.newProducts) {
    assert.equal(p.stock,0); assert.equal(p.attribute7,'0'); assert.equal(p.sellPrice,'19.99'); assert.deepEqual(p.productExtBarcodes,[]);
    assert.equal(p.customerPrices.length,2); assert.ok(p.customerPrices.every(x => BigInt(x.categoryUid) > BigInt(Number.MAX_SAFE_INTEGER)));
  }
  assert.equal(plan.actions[0].products[0].stock,2); assert.notEqual(plan.actions[0].newProducts[0].buyPrice,plan.actions[1].newProducts[0].buyPrice);
  const fields = variants.saveFields(plan,plan.actions[1]); assert.equal(fields.fromUserId,'100'); assert.equal(fields.userId,'200'); assert.equal(JSON.parse(fields.productsJson).length,2);
});
test('string and numeric zero customer UID select category associations',() => {
  for (const customerUid of ['0',0]) assert.deepEqual(variants.memberPrices([{categoryUid:'9007199254743001',customerUid,price:'2',salable:1}]),[{categoryUid:'9007199254743001',price:'2.00',salable:1}]);
});
test('new catalog metadata follows source while cost and units follow target',t=>{
  const {job}=setup(t);
  for(const source of job.sources) if(source.product.userId!=='100') {source.product.attribute10='SYNTH-TARGET-ONLY';source.product.productCommonAttribute.isNewly=0;}
  job.specifications[0].pinyin='synthetic_draw';const plan=variants.preparePlan(job), source=plan.actions[0].newProducts[0], target=plan.actions[1].newProducts[0];
  assert.equal(source.attribute10,target.attribute10);assert.deepEqual(source.productCommonAttribute,target.productCommonAttribute);assert.equal(target.pinyin,'synthetic_draw');
  assert.notEqual(source.buyPrice,target.buyPrice);assert.notDeepEqual(source.productUnitExchangeList,target.productUnitExchangeList);
});
test('individual override remains on existing default and is not inherited by new variants',t => {
  const {plan} = setup(t); assert.ok(plan.actions[0].products[0].customerPrices.some(x => x.customerUid === '9007199254744001' && x.price === '33.00' && x.salable === 0));
  assert.ok(plan.actions[0].newProducts[0].customerPrices.every(x => !x.customerUid));
});
test('zero and ambiguous membership associations are rejected',() => {
  for (const [categoryUid,customerUid] of [['0','0'],['1','2']]) assert.throws(() => variants.memberPrices([{categoryUid,customerUid,price:'2'}]),{code:'MEMBER_ASSOCIATION'});
});
test('omitted empty native fields are supported; a different operation identity is rejected',async t => {
  const {job,api,plan,journal}=setup(t), p=structuredClone(job.sources[0].product);
  for (const k of ['shelfLife','maxStock','minStock']) delete p[k];
  const row=variants.writableProduct(p);assert.equal(row.shelfLife,'');assert.equal(row.maxStock,'');assert.equal(row.minStock,'');
  api.confirmStore=async()=>({userId:'200'});await assert.rejects(variants.executePlan(api,plan,journal),{code:'STORE_MISMATCH'});assert.equal(api.writes.length,0);
});
test('create once, copy only new variants, and recover with reads only',async t => {
  const {api,plan,journal} = setup(t); const report = await variants.executePlan(api,plan,journal);
  assert.equal(report.verified,true); assert.equal(report.records.length,6); assert.deepEqual(api.writes.map(([r]) => r),fixture.expected.writeRoutes);
  const recovery = await variants.executePlan(api,plan,journal); assert.equal(recovery.verified,true); assert.equal(recovery.readOnlyRecovery,true); assert.equal(api.writes.length,3);
  assert.equal(fs.statSync(journal).mode & 0o777,0o600);
});
test('timeout after source creation does not replay or silently continue copies',async t => {
  const {api,plan,journal} = setup(t); api.failAfterWrite=1; await assert.rejects(variants.executePlan(api,plan,journal));
  const recovered = await variants.executePlan(api,plan,journal); assert.equal(recovered.verified,false); assert.equal(recovered.missing.length,4); assert.equal(api.writes.length,1);
});
test('timeout after last copy can reconcile as complete without a new write',async t => {
  const {api,plan,journal} = setup(t); api.failAfterWrite=3; await assert.rejects(variants.executePlan(api,plan,journal));
  assert.equal((await variants.executePlan(api,plan,journal)).verified,true); assert.equal(api.writes.length,3);
});
test('disabled alternate-barcode collision blocks all writes',async t => {
  const {api,plan,job,journal} = setup(t), p=structuredClone(api.products.values().next().value);
  Object.assign(p,{id:'9991',uid:'9992',userId:'300',enable:0,barcode:'OTHER-SYNTH',productExtBarcodes:[{extBarcode:job.specifications[0].barcode}]}); api.products.set(p.id,p);
  await assert.rejects(variants.executePlan(api,plan,journal),{code:'BARCODE_CONFLICT'}); assert.equal(api.writes.length,0);
});
test('concurrent protected source edit blocks all writes',async t => {
  const {api,plan,journal} = setup(t); api.products.get('1001').description='Synthetic concurrent edit';
  await assert.rejects(variants.executePlan(api,plan,journal),{code:'PROTECTED_PRODUCT_CHANGE'}); assert.equal(api.writes.length,0);
});
test('member owner and actual group membership are checked independently',async t=>{
  const {api,plan,journal}=setup(t);await variants.executePlan(api,plan,journal);const action=plan.actions[0];
  const record=api.envelope([...api.products.values()].find(p=>p.barcode===action.newProducts[0].barcode&&p.userId==='100'));
  record.product.customerPrices[0].customerUserId='200';assert.throws(()=>variants.verifyCreated(plan,action,record),{code:'MEMBER_OWNER_MISMATCH'});
  record.product.customerPrices[0].customerUserId='100';record.moreSpecProducts.pop();assert.throws(()=>variants.verifyCreated(plan,action,record),{code:'CREATED_GROUP_MISMATCH'});
});
test('concurrent membership owner change blocks all writes',async t=>{
  const {api,plan,journal}=setup(t);api.products.get('1001').customerPrices[0].customerUserId='200';
  await assert.rejects(variants.executePlan(api,plan,journal),{code:'PROTECTED_PRODUCT_CHANGE'});assert.equal(api.writes.length,0);
});
test('tampered opening stock in a prepared plan blocks all writes',async t => {
  const {api,plan,journal} = setup(t); plan.actions[0].products[1].stock=12;
  await assert.rejects(variants.executePlan(api,plan,journal),{code:'PLAN_CHANGED'}); assert.equal(api.writes.length,0);
});
test('incomplete group, missing default, conversions, unknown sources/tiers and stock inputs are rejected',t => {
  for (const mutation of ['coverage','default','conversion','source','tier','stock']) {
    const {job}=setup(t);
    if (mutation==='coverage') job.sources.pop(); else if (mutation==='default') job.sources[0].product.attribute7='0';
    else if (mutation==='conversion') job.sources[0].caseproductItems=[{synthetic:true}]; else if (mutation==='source') job.specifications[0].sourceUid='999';
    else if (mutation==='tier') job.specifications[0].memberPrices[0].categoryUid='999'; else job.specifications[0].stock=12;
    assert.throws(() => variants.preparePlan(job),undefined,mutation);
  }
});
test('independent readback catches category bindings corrupted by a server response',async t => {
  const {api,plan,journal}=setup(t); api.corruptMemberBinding=true;
  await assert.rejects(variants.executePlan(api,plan,journal)); assert.equal(api.writes.length,1); assert.equal(JSON.parse(fs.readFileSync(journal)).stage,'reconcile_required');
});
test('Python CLI and Node produce the same plan from the shared synthetic job',t => {
  const {job,plan,dir}=setup(t), file=path.join(dir,'job.json'); fs.writeFileSync(file,JSON.stringify(job));
  const run=spawnSync('python3',['-B',path.join(__dirname,'../scripts/product_variants.py'),'--job',file],{encoding:'utf8'});
  assert.equal(run.status,0,run.stderr); assert.deepEqual(JSON.parse(run.stdout),plan);
});
test('variant request adapter scopes routes, encodes JSON forms, preserves IDs and verifies identity',async()=>{
  const calls=[],origin='https://pospal.example.test';let wrong=false;
  const requestContext={fetch:async(url,input)=>{
    calls.push({url,input});const body=url.endsWith('/Setting/Info')?`<script>var userId = '${wrong?'200':'100'}';</script>`:'{"successed":true,"uid":9223372036854775701}';
    return {url:()=>url,status:()=>200,body:async()=>Buffer.from(body),dispose:async()=>{}};
  }};
  const api=variants.createVariantAdapter({requestContext,origin,operationUserId:'100'});assert.deepEqual(await api.confirmStore(),{userId:'100'});
  const answer=await api.post('/Product/CopyNewProductsToStores',{productsJson:'[{"id":0}]',fromUserId:'100',userId:'200'});
  assert.equal(answer.uid,'9223372036854775701');assert.equal(new URLSearchParams(calls[1].input.data).get('productsJson'),'[{"id":0}]');
  assert.equal(calls[1].input.maxRedirects,0);assert.equal(calls[1].input.maxRetries,0);
  await assert.rejects(api.post('/Product/CopyProducts',{}),{code:'AUDIT_ROUTE'});wrong=true;await assert.rejects(api.confirmStore(),{code:'STORE_MISMATCH'});
});
