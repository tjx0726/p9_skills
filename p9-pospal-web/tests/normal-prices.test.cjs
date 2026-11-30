'use strict';
const test=require('node:test'),assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),os=require('node:os');
const {execFileSync,spawnSync}=require('node:child_process');
const n=require('../scripts/normal-prices.cjs'),prices=require('../scripts/price-schedule.cjs');
const fixture=JSON.parse(fs.readFileSync(path.join(__dirname,'normal-price-fixtures.json'),'utf8'));
const clone=structuredClone;
const error=code=>Object.assign(new Error(code),{code});
const escape=text=>text.replace(/&/g,'&amp;').replace(/"/g,'&quot;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
class Service {
  constructor(options={}) {
    this.products=clone(fixture.before);this.options=options;this.calls=[];this.rules=new Map();this.summaryCalls=new Map();this.nextRule=900;
    for(let index=0;index<(options.extra||0);index++) {
      const p=clone(fixture.before[2]);Object.assign(p,{id:String(1000+index),uid:String(900000000000001000n+BigInt(index)),customerPrices:[]});this.products.push(p);
    }
  }
  async confirmStore(){this.calls.push('confirm');}
  async post(route,form) {
    this.calls.push(route);
    if(route.endsWith('LoadSubStoresWithGradeDDLJson'))return {successed:true,stores:[{id:100},{id:101},{id:102}]};
    if(route.endsWith('LoadProductSummary')||route.endsWith('LoadProductsByPage')) {
      let values=this.products.filter(p=>String(p.userId)===form.userId&&p.enable===form.enable);
      if(route.endsWith('LoadProductSummary')){
        const key=form.userId+':'+form.enable;this.summaryCalls.set(key,(this.summaryCalls.get(key)||0)+1);
        return {successed:true,totalRecord:values.length+(this.options.counts_changed&&this.summaryCalls.get(key)>1?1:0)};
      }
      const page=this.options.repeated_page?1:form.pageIndex;values=values.slice((page-1)*100,page*100);
      return {successed:true,contentView:values.map(p=>`<tr data="${p.id}" data-uid="${p.uid}"></tr>`).join('')};
    }
    if(route.endsWith('QueryProductForPriceSchedule')) {
      if(this.options.permission_denied)throw error('ACCESS_OR_SESSION');if(this.options.oversized)throw error('RESPONSE_TOO_LARGE');
      let values=this.products.filter(p=>String(p.userId)===form.userId&&p.enable===1);if(this.options.partial_native)values=values.slice(0,1);
      const rows=values.map(p=>{const row={uid:p.uid,productName:p.name,productBarcode:p.barcode,stock:p.stock,buyPrice:p.buyPrice,
        productSellPrice:p.sellPrice,sellPrice2:p.sellPrice2??null,productCustomerPrice:p.customerPrice,IsCustomerDiscount:p.isCustomerDiscount,
        productCustomerPrices:p.customerPrices.filter(t=>t.customerUid==='0').map(t=>({customerCategoryTxtUid:t.categoryUid,customerCategoryUid:t.categoryUid,customerUserId:0,price:t.price}))};
        return '<tr rowJson="'+escape(JSON.stringify(row))+'"></tr>';});
      return {successed:true,productNum:values.length,view:rows.join('')};
    }
    if(route.endsWith('FindProduct')) {
      const p=clone(this.products.find(p=>p.id===form.productId));if(this.options.wrong_store)p.userId=999;return {successed:true,product:p};
    }
    if(route.endsWith('LoadProductPriceScheduleList'))return {successed:true,view:[...this.rules.values()].map(r=>r.remark).join(' ')};
    if(route.endsWith('SaveProductPriceSchedule')){
      const fields=new URLSearchParams(form),items=JSON.parse(fields.get('productDiscounts')),ruleId=String(++this.nextRule);
      this.rules.set(ruleId,{id:ruleId,userId:fields.get('rule[userId]'),assignUserIds:fields.getAll('rule[assignUserIds][]'),executionType:0,state:0,syncPriceLabel:0,
        remark:fields.get('rule[remark]'),orderNumber:'SYNTHETIC-'+ruleId,products:items.map(i=>({productTxtUid:i.productUid,presetPrice:Number(i.presetPrice),
        productCustomerPrices:i.productCustomerPrices.map(t=>({customerCategoryTxtUid:t.customerCategoryUid,price:Number(t.price)}))}))});
      if(this.options.rule_scope)this.rules.get(ruleId).assignUserIds=['999'];if(this.options.save_timeout)throw error('TRANSPORT_OR_RESPONSE');
      return {successed:true,ruleId,execNow:false};
    }
    if(route.endsWith('FindProductPriceSchedule'))return {successed:true,rule:clone(this.rules.get(form.ruleId))};
    if(route.endsWith('BatchProductPriceSchedule')){
      if(this.options.execute_before_timeout)throw error('TRANSPORT_OR_RESPONSE');const rule=this.rules.get(form.id);rule.state=1;
      for(const wanted of rule.products)for(const p of this.products){
        if(p.uid!==wanted.productTxtUid||!rule.assignUserIds.includes(String(p.userId)))continue;
        for(const tier of wanted.productCustomerPrices){
          const existing=p.customerPrices.find(t=>t.categoryUid===tier.customerCategoryTxtUid&&t.customerUid==='0');
          if(existing)existing.price=tier.price;
          else {const c=tier.customerCategoryTxtUid;p.customerPrices.push({id:'990'+p.id,uid:'6000000000000099'+p.id,userId:p.userId,productUid:p.uid,customerUserId:Number(fixture.scope.normalCategory.ownerUserId),
            categoryUid:c,categoryTxtUid:c,customerUid:'0',customerTxtUid:'0',price:tier.price,salable:1});}
        }
        p.updatedDatetime='after';if(this.options.side_effect)p.stock++;
      }
      if(this.options.execute_timeout)throw error('TRANSPORT_OR_RESPONSE');return {successed:true};
    }
    throw Error('Unexpected synthetic route');
  }
}
async function prepare(service=new Service()){
  const snapshot=await n.scanCatalogue(service,fixture.scope);return {snapshot,plan:n.preparePlan(snapshot,fixture.operationKey,fixture.executionTime,2)};
}
async function executeCase(options){
  const service=new Service(options),{plan}=await prepare(service),dir=fs.mkdtempSync(path.join(os.tmpdir(),'normal-test-'));
  try {
    const execute=async()=>{try{return await n.executePlan(service,plan,dir);}catch(e){return {error:e.code};}};
    const first=await execute(),second=await execute();return {first,second,writes:service.calls.filter(c=>c.endsWith('SaveProductPriceSchedule')||c.endsWith('BatchProductPriceSchedule'))};
  }finally{fs.rmSync(dir,{recursive:true});}
}
test('complete Normal scope preserves exact IDs, per-SKU retail, zero, missing wholesale and private overrides',async()=>{
  const {snapshot,plan}=await prepare();assert.equal(snapshot.records.length,8);assert.equal(plan.changes.length,4);
  assert.deepEqual(plan.batches.map(b=>b.scope.assignUserIds),[['101'],['101'],['102']]);
  assert.equal(plan.batches[0].productDiscounts[0].sellPrice2,'');assert.equal(plan.batches[0].productDiscounts[0].oldStock,'0.25');
  assert.equal(plan.batches[0].productDiscounts[1].presetPrice,'0.00');assert.equal(plan.batches[0].productDiscounts[0].productUid,fixture.before[0].uid);
});
test('Normal catalogue covers multiple pages and bounded full-detail fallback, including disabled products',async()=>{
  const {snapshot}=await prepare(new Service({extra:101}));assert.equal(snapshot.records.length,109);assert.equal(snapshot.coverage[0].pages,2);
  for(const option of ['partial_native','oversized']){const r=await prepare(new Service({[option]:true}));assert.equal(r.plan.changes.length,4);assert.equal(r.snapshot.coverage[0].source,'details');}
});
test('changed counts, repeated pages, wrong stores and denied access stop the audit',async()=>{
  for(const [options,code] of [[{counts_changed:true},'CATALOGUE_CHANGED'],[{wrong_store:true},'PRODUCT_IDENTITY'],[{permission_denied:true},'ACCESS_OR_SESSION'],[{extra:101,repeated_page:true},'INCOMPLETE_COVERAGE']])
    await assert.rejects(prepare(new Service(options)),{code});
});
test('Normal input drift and altered price plans stop before any write',async()=>{
  const {snapshot,plan}=await prepare();const wrong=clone(fixture.scope);wrong.normalCategory.discount='80';assert.throws(()=>n.scopeInput(wrong),{code:'NORMAL_CATEGORY'});
  const incomplete=clone(snapshot);incomplete.coverage[0].total++;assert.throws(()=>n.preparePlan(incomplete,fixture.operationKey,fixture.executionTime),{code:'INCOMPLETE_COVERAGE'});
  const service=new Service(),dir=fs.mkdtempSync(path.join(os.tmpdir(),'normal-tamper-'));plan.batches[0].productDiscounts[0].presetPrice='100';
  try{await assert.rejects(n.executePlan(service,plan,dir),{code:'PLAN_CHANGED'});assert.deepEqual(service.calls,[]);}finally{fs.rmSync(dir,{recursive:true});}
});
test('Normal writes occur once and an existing journal only performs independent reads',async()=>{
  const result=await executeCase({});assert.equal(result.first.verified,true);assert.equal(result.second.readOnlyRecovery,true);assert.equal(result.writes.length,6);
  assert.equal(result.first.remainingDifferences,0);assert.equal(result.first.batches.reduce((n,b)=>n+b.normalTiersInserted,0),1);
});
test('Normal uncertain replies, store-scope drift and stock side effects cannot replay writes',async()=>{
  for(const [options,code,writes] of [[{save_timeout:true},'TRANSPORT_OR_RESPONSE',1],[{execute_before_timeout:true},'BATCH_RECONCILE_REQUIRED',2],
    [{side_effect:true},'BATCH_RECONCILE_REQUIRED',2],[{rule_scope:true},'RULE_STORE_SCOPE',1]]){const result=await executeCase(options);assert.equal(result.first.error,code);assert.equal(result.writes.length,writes);}
  assert.equal((await executeCase({execute_timeout:true})).first.verified,true);
});
test('Normal readback protects pricing flags, blocked salability and persisted/default timing data',async()=>{
  const service=new Service(),{plan}=await prepare(service),dir=fs.mkdtempSync(path.join(os.tmpdir(),'normal-protect-'));
  try{
    await n.executePlan(service,plan,dir);const ids=new Set(plan.changes.map(c=>c.id)),before=fixture.before.filter(p=>ids.has(p.id)),after=service.products.filter(p=>ids.has(p.id)),category=fixture.scope.normalCategory.uid;
    for(const field of ['stock','buyPrice','enable','isCustomerDiscount','customerPrice']){const changed=clone(after);changed[0][field]=999;assert.equal(n.verifyProducts(before,changed,category,fixture.scope.normalCategory.ownerUserId).verified,false);}
    const blocked=clone(after);blocked[1].customerPrices[0].salable=1;assert.equal(n.verifyProducts(before,blocked,category,fixture.scope.normalCategory.ownerUserId).verified,false);
    const timing=clone(after);timing[0].ProductTimingRuleList[0].excessAmount=999;assert.equal(n.verifyProducts(before,timing,category,fixture.scope.normalCategory.ownerUserId).verified,false);
  }finally{fs.rmSync(dir,{recursive:true});}
});
test('retained Node offline CLI agrees with the module and suppresses raw invalid arguments',async()=>{
  const {snapshot,plan}=await prepare(),dir=fs.mkdtempSync(path.join(os.tmpdir(),'normal-cli-')),source=path.join(dir,'snapshot.json'),script=path.join(__dirname,'../scripts/normal-prices.cjs');
  try{
    fs.writeFileSync(source,JSON.stringify(snapshot));const result=spawnSync(process.execPath,[script,'plan','--snapshot',source,'--operation-key',fixture.operationKey,'--execution-time',fixture.executionTime,'--batch-size','2'],{encoding:'utf8'});
    assert.equal(result.status,0);assert.deepEqual(JSON.parse(result.stdout),plan);
    const invalid=spawnSync(process.execPath,[script,'--unexpected=private-marker'],{encoding:'utf8'});assert.equal(invalid.status,1);assert.doesNotMatch(invalid.stdout+invalid.stderr,/private-marker/);
  }finally{fs.rmSync(dir,{recursive:true});}
});
test('authorised Node adapter preserves form-array keys and lossless IDs, rejecting wrong stores and routes',async()=>{
  const calls=[],origin='https://pospal.example.test';let wrong=false;
  const requestContext={fetch:async(url,input)=>{calls.push({url,input});const value=url.endsWith('/Setting/Info')?`<script>var userId = '${wrong?'999':'100'}';</script>`:'{"successed":true,"uid":9223372036854775701}';
    return {url:()=>url,status:()=>200,body:async()=>Buffer.from(value),dispose:async()=>{}};}};
  const api=n.createAuditAdapter({requestContext,origin,operationUserId:'100'});await api.confirmStore();
  const result=await api.post('/Product/SaveProductPriceSchedule',[['rule[assignUserIds][]','101'],['rule[assignUserIds][]','102']]);
  assert.equal(result.uid,'9223372036854775701');assert.deepEqual(new URLSearchParams(calls[1].input.data).getAll('rule[assignUserIds][]'),['101','102']);
  await assert.rejects(api.post('/Product/SaveProduct',{}),{code:'AUDIT_ROUTE'});wrong=true;await assert.rejects(api.confirmStore(),{code:'STORE_MISMATCH'});
});
test('Normal category owner is bound separately from affected stores, and missing defaults or invalid dates stop',async()=>{
  const {snapshot,plan}=await prepare(),wrong=clone(snapshot);wrong.scope.normalCategory.ownerUserId='999';
  assert.throws(()=>n.preparePlan(wrong,fixture.operationKey,fixture.executionTime),{code:'NORMAL_CATEGORY_OWNER'});
  assert.throws(()=>n.preparePlan(snapshot,undefined,fixture.executionTime),{code:'OPERATION_KEY'});
  assert.throws(()=>n.preparePlan(snapshot,fixture.operationKey,'2001-02-31 12:00:00'),{code:'EXECUTION_TIME'});
  const service=new Service();service.products[4].customerPrice=null;await assert.rejects(prepare(service),{code:'MISSING_MEMBER_FALLBACK'});
  const forbidden=path.join(__dirname,'../forbidden-normal-journal');await assert.rejects(n.executePlan(new Service(),plan,forbidden),{code:'PACKAGE_DATA_LOCATION'});assert.equal(fs.existsSync(forbidden),false);
});
test('a new journal cannot repeat a pending Normal operation and an aligned catalogue causes no business writes',async()=>{
  const service=new Service({save_timeout:true}),{plan}=await prepare(service),first=fs.mkdtempSync(path.join(os.tmpdir(),'normal-pending-')),second=fs.mkdtempSync(path.join(os.tmpdir(),'normal-newpath-'));
  try{
    await assert.rejects(n.executePlan(service,plan,first),{code:'TRANSPORT_OR_RESPONSE'});
    await assert.rejects(n.executePlan(service,plan,second),{code:'EXISTING_OPERATION'});
    assert.equal(service.calls.filter(c=>c.endsWith('SaveProductPriceSchedule')).length,1);
  }finally{fs.rmSync(first,{recursive:true});fs.rmSync(second,{recursive:true});}
  const done=new Service(),prepared=await prepare(done),directory=fs.mkdtempSync(path.join(os.tmpdir(),'normal-aligned-'));
  try{
    await n.executePlan(done,prepared.plan,directory);const snapshot=await n.scanCatalogue(done,fixture.scope),noop=n.preparePlan(snapshot,'synthetic-noop-task',fixture.executionTime),next=path.join(directory,'noop');done.calls=[];
    assert.equal((await n.executePlan(done,noop,next)).verified,true);assert.equal(done.calls.some(c=>c.endsWith('SaveProductPriceSchedule')||c.endsWith('BatchProductPriceSchedule')),false);
  }finally{fs.rmSync(directory,{recursive:true});}
});
test('Python and retained Node Normal workflows agree on shared plans, wire forms and six mutation/recovery scenarios',async()=>{
  const {snapshot,plan}=await prepare();const executions={};
  for(const [name,options] of Object.entries({normal:{},save_timeout:{save_timeout:true},execute_timeout:{execute_timeout:true},execute_before_timeout:{execute_before_timeout:true},side_effect:{side_effect:true},rule_scope:{rule_scope:true}}))executions[name]=await executeCase(options);
  const forms=plan.batches.map(b=>{const map={};for(const [key,value] of new URLSearchParams(prices.saveForm(b)))(map[key]??=[]).push(value);return map;});
  const python=JSON.parse(execFileSync('python3',['-B',path.join(__dirname,'test_normal_prices.py'),'--parity-json'],{encoding:'utf8',maxBuffer:8*1024*1024}));
  assert.deepEqual({snapshot,plan,forms,executions},python);
});
