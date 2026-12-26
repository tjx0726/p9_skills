'use strict';
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const { parseArgs, isDeepStrictEqual: equal } = require('node:util');
const { idString, parseLossless } = require('./games.cjs');
const { formEncode, parseEnvelope } = require('./direct.cjs');
const { saveForm, verifyRule } = require('./price-schedule.cjs');
function failure(code) { const error = new Error(code); error.code = code; return error; }
function need(condition, code) { if (!condition) throw failure(code); }
function id(value) { try { return idString(value); } catch { throw failure('PRODUCT_INPUT'); } }
function money(value) {
  const text = String(value); need(/^\d+(?:\.\d{1,2})?$/.test(text), 'PRICE_INPUT');
  const [whole, fraction = ''] = text.split('.');
  const result = BigInt(whole).toString() + '.' + fraction.padEnd(2, '0');
  need(result.length <= 9, 'PRICE_INPUT'); return result;
}
function numberText(value) {
  const parts = String(value).toLowerCase().split('e');
  let result = parts[0];
  if (parts.length === 2) {
    const negative = result.startsWith('-'); result = result.replace('-', '');
    const point = (result.includes('.') ? result.indexOf('.') : result.length) + Number(parts[1]);
    const digits = result.replace('.', ''); need(Number.isInteger(point) && Math.abs(point) < 200, 'PRODUCT_SCHEMA');
    result = point <= 0 ? '0.' + '0'.repeat(-point) + digits : point >= digits.length ? digits + '0'.repeat(point - digits.length) : digits.slice(0, point) + '.' + digits.slice(point);
    if (negative) result = '-' + result;
  }
  need(/^-?\d+(?:\.\d+)?$/.test(result), 'PRODUCT_SCHEMA');
  return result.includes('.') ? result.replace(/0+$/, '').replace(/\.$/, '') : result;
}
function decodeAttribute(text) {
  return text.replace(/&(#x[0-9a-f]+|#\d+|[a-z]+);/gi, (_all, key) => {
    const names = { quot: '"', apos: "'", amp: '&', lt: '<', gt: '>', nbsp: '\u00a0' };
    if (Object.hasOwn(names, key)) return names[key];
    need(key.startsWith('#'), 'HTML_SCHEMA');
    const code = key[1].toLowerCase() === 'x' ? parseInt(key.slice(2), 16) : Number(key.slice(1));
    need(code > 0 && code <= 0x10ffff && !(code >= 0xd800 && code <= 0xdfff), 'HTML_SCHEMA');
    return String.fromCodePoint(code);
  });
}
function rows(source) {
  const seeds = [], native = [];
  for (const tag of source.matchAll(/<tr\b(?:[^"'<>]|"[^"]*"|'[^']*')*>/gi)) {
    const attrs = {};
    for (const match of tag[0].matchAll(/([\w:-]+)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'=<>`]+))/g)) {
      const key = match[1].toLowerCase(); need(!Object.hasOwn(attrs, key), 'HTML_SCHEMA');
      attrs[key] = decodeAttribute(match[2] ?? match[3] ?? match[4]);
    }
    if (Object.hasOwn(attrs, 'rowjson')) native.push(parseLossless(attrs.rowjson));
    if (/^\d+$/.test(attrs.data) && attrs['data-uid']) seeds.push({ id: id(attrs.data), uid: id(attrs['data-uid']) });
  }
  return { seeds, native };
}
function scopeInput(scope) {
  const result = structuredClone(scope), stores = scope.storeIds.map(id), category = scope.normalCategory;
  need(stores.length > 0 && new Set(stores).size === stores.length && stores.every(s => BigInt(s) > 0n), 'STORE_SCOPE');
  need(typeof (scope.includeDisabled === undefined ? true : scope.includeDisabled) === 'boolean', 'SCOPE_INPUT');
  need(category.name === 'Normal' && money(category.discount) === '100.00', 'NORMAL_CATEGORY');
  need(BigInt(id(scope.operationUserId)) > 0n && BigInt(id(category.uid)) > 0n && BigInt(id(category.ownerUserId)) > 0n, 'NORMAL_CATEGORY');
  return { ...result, operationUserId: id(scope.operationUserId), storeIds: stores, includeDisabled: scope.includeDisabled === undefined ? true : scope.includeDisabled,
    normalCategory: { ...category, uid: id(category.uid), ownerUserId: id(category.ownerUserId) } };
}
function tiersInput(tiers, native = false) {
  const result = [];
  for (const tier of tiers || []) {
    if (id(native ? tier.customerUserId ?? '0' : tier.customerUid ?? '0') !== '0') continue;
    result.push({ categoryUid: id(native ? tier.customerCategoryTxtUid : tier.categoryUid), price: money(tier.price) });
  }
  need(new Set(result.map(t => t.categoryUid)).size === result.length, 'DUPLICATE_MEMBER_TIER');
  return result.sort((a,b) => a.categoryUid < b.categoryUid ? -1 : a.categoryUid > b.categoryUid ? 1 : 0);
}
function projectProduct(product) {
  need(Number.isInteger(product.isCustomerDiscount) && [0,1].includes(product.isCustomerDiscount), 'PRODUCT_SCHEMA');
  return { ...Object.fromEntries(['id','uid','userId'].map(k => [k,id(product[k])])),
    ...Object.fromEntries(['name','barcode','stock','buyPrice'].map(k => [k,product[k] ?? null])),
    enable: product.enable, sellPrice: money(product.sellPrice), sellPrice2: product.sellPrice2 == null ? null : money(product.sellPrice2),
    customerPrice: product.customerPrice == null ? null : money(product.customerPrice), isCustomerDiscount: product.isCustomerDiscount,
    customerPrices: tiersInput(product.customerPrices) };
}
function projectNative(row, seed) {
  need(Number.isInteger(row.IsCustomerDiscount) && [0,1].includes(row.IsCustomerDiscount), 'PRODUCT_SCHEMA');
  return { ...seed, name: row.productName, barcode: row.productBarcode, stock: row.stock, buyPrice: row.buyPrice,
    sellPrice: money(row.productSellPrice), sellPrice2: row.sellPrice2 == null ? null : money(row.sellPrice2),
    customerPrice: row.productCustomerPrice == null ? null : money(row.productCustomerPrice), isCustomerDiscount: row.IsCustomerDiscount,
    customerPrices: tiersInput(row.productCustomerPrices, true) };
}
function difference(record, category) {
  const tiers = record.customerPrices.filter(t => t.categoryUid === category);
  need(tiers.length <= 1, 'DUPLICATE_MEMBER_TIER');
  if (tiers.length) return tiers[0].price !== record.sellPrice ? 'explicit' : null;
  if (record.isCustomerDiscount === 1) return null;
  need(record.customerPrice != null, 'MISSING_MEMBER_FALLBACK');
  return record.customerPrice !== record.sellPrice ? 'fallback' : null;
}
async function readProducts(api, seeds) {
  const result = [];
  for (const seed of seeds) {
    const reply = await api.post('/Product/FindProduct', { productId: seed.id });
    need(reply.successed === true && reply.product && typeof reply.product === 'object', 'PRODUCT_CONTRACT');
    need(['id','uid','userId'].every(k => id(reply.product[k]) === id(seed[k])), 'PRODUCT_IDENTITY');
    result.push(reply.product);
  }
  return result;
}
async function scanCatalogue(api, input, maxPages = 1000) {
  const scope = scopeInput(input);
  need(Number.isInteger(maxPages) && maxPages >= 1 && maxPages <= 10000, 'PAGE_LIMIT');
  await api.confirmStore();
  const visible = await api.post('/Account/LoadSubStoresWithGradeDDLJson', { withParent: true });
  need(visible.successed === true && scope.storeIds.every(s => visible.stores.some(v => id(v.id) === s)), 'STORE_VISIBILITY');
  const records = [], products = [], coverage = [];
  for (const store of scope.storeIds) for (const enable of scope.includeDisabled ? [1,0] : [1]) {
    const form = { userId: store, groupBySpu: false, categorysJson: '[]', enable, supplierUid: '', productTagUidsJson: '[]', keyword: '' };
    async function count() {
      const reply = await api.post('/Product/LoadProductSummary', form), total = reply.totalRecord;
      need(reply.successed === true && Number.isSafeInteger(total) && total >= 0, 'PRODUCT_SUMMARY'); return total;
    }
    const total = await count(), pages = Math.ceil(total / 100); need(pages <= maxPages, 'INCOMPLETE_COVERAGE');
    const seeds = [];
    for (let index = 1; index <= pages; index++) {
      const reply = await api.post('/Product/LoadProductsByPage', { ...form, pageIndex: index, pageSize: 100, orderColumn: '', asc: false });
      need(reply.successed === true && typeof reply.contentView === 'string', 'PRODUCT_PAGE');
      const page = rows(reply.contentView).seeds; need(page.length === Math.min(100,total - (index - 1) * 100), 'INCOMPLETE_COVERAGE');
      seeds.push(...page.map(s => ({ ...s, userId: store, enable })));
    }
    need(new Set(seeds.map(s => s.id)).size === total && new Set(seeds.map(s => s.uid)).size === total, 'DUPLICATE_PRODUCT');
    let native = null;
    if (enable && total) {
      try {
        const reply = await api.post('/Product/QueryProductForPriceSchedule', { userId: store, categoryUidsJson: '[]', supplierUid: '', keyword: '', createdDatetime: '', accurateKeyword: true, forceAccurateKeyword: false });
        need(reply.successed === true && typeof reply.view === 'string', 'BULK_SCHEMA');
        const values = rows(reply.view).native, uids = new Set(values.map(r => id(r.uid)));
        if (reply.productNum === total && values.length === total && seeds.every(s => uids.has(s.uid))) {
          native = new Map(values.map(r => [id(r.uid),r])); need(native.size === total, 'DUPLICATE_PRODUCT');
        }
      } catch (error) { if (error.code !== 'RESPONSE_TOO_LARGE') throw error; }
    }
    const full = new Map(native ? [] : (await readProducts(api,seeds)).map(p => [id(p.id),p]));
    for (const seed of seeds) {
      const record = native ? projectNative(native.get(seed.uid),seed) : projectProduct(full.get(seed.id));
      need(record.enable === enable && [0,1].includes(record.isCustomerDiscount), 'PRODUCT_SCOPE');
      if (difference(record,scope.normalCategory.uid)) {
        const product = full.get(seed.id) || (await readProducts(api,[seed]))[0];
        need(equal(projectProduct(product),record), 'CONCURRENT_PRODUCT_CHANGE'); products.push(product);
      }
      records.push(record);
    }
    await api.confirmStore(); need(await count() === total, 'CATALOGUE_CHANGED');
    coverage.push({ userId: store, enable, total, pages, source: native ? 'native' : 'details' });
  }
  need(new Set(records.map(r => r.id)).size === records.length, 'DUPLICATE_PRODUCT');
  return { schemaVersion: 1, scope, coverage, records, products };
}
function validateSnapshot(snapshot) {
  const scope = scopeInput(snapshot.scope), category = scope.normalCategory.uid, {records,products,coverage} = snapshot;
  need(snapshot.schemaVersion === 1 && new Set(records.map(r => r.id)).size === records.length, 'SNAPSHOT_SCHEMA');
  const scopes = scope.storeIds.flatMap(s => (scope.includeDisabled ? [1,0] : [1]).map(e => `${s}:${e}`));
  need(coverage.length === scopes.length && equal(coverage.map(r => `${r.userId}:${r.enable}`).sort(), [...scopes].sort()), 'INCOMPLETE_COVERAGE');
  for (const row of coverage) need(Number.isInteger(row.total) && row.total >= 0 && row.total === records.filter(r => r.userId === row.userId && r.enable === row.enable).length, 'INCOMPLETE_COVERAGE');
  need(records.every(r => scopes.includes(`${r.userId}:${r.enable}`)), 'STORE_SCOPE');
  const changes = new Map(records.filter(r => difference(r,category)).map(r => [r.id,difference(r,category)]));
  need(products.length === changes.size && equal(products.map(p => id(p.id)).sort(),[...changes.keys()].sort()), 'TARGET_BASELINE');
  for (const product of products) for (const tier of product.customerPrices) if (id(tier.categoryUid) === category && id(tier.customerUid) === '0') need(id(tier.customerUserId) === scope.normalCategory.ownerUserId, 'NORMAL_CATEGORY_OWNER');
  const byId = new Map(records.map(r => [r.id,r])); need(products.every(p => equal(projectProduct(p),byId.get(id(p.id)))), 'TARGET_BASELINE');
  return { scope, changes };
}
function preparePlan(snapshot, operationKey, executionTime, batchSize = 100) {
  const {scope,changes} = validateSnapshot(snapshot), category = scope.normalCategory.uid, batches = [];
  need(typeof operationKey === 'string' && /^[A-Za-z0-9_-]{8,60}$/.test(operationKey), 'OPERATION_KEY');
  need(typeof executionTime === 'string' && /^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$/.test(executionTime) && Number.isFinite(Date.parse(executionTime.replace(' ','T')+'Z')), 'EXECUTION_TIME');
  need(new Date(executionTime.replace(' ','T')+'Z').toISOString().slice(0,19) === executionTime.replace(' ','T') && Number(executionTime.slice(0,4)) > 0, 'EXECUTION_TIME');
  need(Number.isInteger(batchSize) && batchSize >= 1 && batchSize <= 100, 'BATCH_SIZE');
  for (const store of scope.storeIds) {
    const targets = snapshot.products.filter(p => id(p.userId) === store).sort((a,b) => id(a.id) < id(b.id) ? -1 : id(a.id) > id(b.id) ? 1 : 0);
    for (let offset=0;offset<targets.length;offset+=batchSize) {
      const before = structuredClone(targets.slice(offset,offset+batchSize)), items = [], key = operationKey+'-'+(batches.length+1);
      for (const product of before) {
        const uid = id(product.uid), amount = money(product.sellPrice);
        const tiers = tiersInput(product.customerPrices).map(t => ({ customerCategoryUid: t.categoryUid, price: t.categoryUid === category ? amount : t.price, productUid: uid }));
        if (!tiers.some(t => t.customerCategoryUid === category)) tiers.push({ customerCategoryUid: category, price: amount, productUid: uid });
        items.push({ barcode: product.barcode, productUid: uid, discount: '100', oldSellPrice: amount, presetPrice: amount,
          sellPrice2: product.sellPrice2 == null ? '' : money(product.sellPrice2), oldStock: numberText(product.stock), oldBuyPrice: product.buyPrice,
          tmpIsCustomerDiscount: false, productCustomerPrices: tiers });
      }
      batches.push({ rule: { id: '0', userId: scope.operationUserId, assignUserIds: [store], timeType: '0', executionType: '0', executionTime,
        remark: 'Normal equals sellPrice ['+key+']' }, scope: { operationUserId: scope.operationUserId, assignUserIds: [store], operationKey: key }, productDiscounts: items, before });
    }
  }
  const byId=new Map(snapshot.records.map(r=>[r.id,r]));
  const changeRows=[...changes].sort((a,b)=>a[0]<b[0]?-1:a[0]>b[0]?1:0).map(([id,reason])=>{
    const record=byId.get(id),tier=record.customerPrices.find(t=>t.categoryUid===category);
    return {...Object.fromEntries(['id','uid','userId','name','barcode','enable'].map(k=>[k,record[k]])),reason,
      oldNormalPrice:tier?tier.price:record.customerPrice,newNormalPrice:record.sellPrice};
  });
  const summary={scannedRecords:snapshot.records.length,changedRecords:changeRows.length,distinctProductUids:new Set(changeRows.map(r=>r.uid)).size,
    normalTiersToInsert:changeRows.filter(r=>r.reason==='fallback').length,zeroRetailTargets:changeRows.filter(r=>r.newNormalPrice==='0.00').length,
    disabledTargets:changeRows.filter(r=>r.enable===0).length,changedByStore:Object.fromEntries(scope.storeIds.map(store=>[store,changeRows.filter(r=>r.userId===store).length]))};
  return { schemaVersion: 1, snapshot: structuredClone(snapshot), operationKey, executionTime, batchSize, batches, changes:changeRows,summary };
}
function verifyProducts(before, after, category, categoryOwnerId) {
  need(before.length === after.length,'READBACK_INCOMPLETE');
  const actual = new Map(after.map(p => [id(p.id),structuredClone(p)]));
  need(actual.size === after.length && before.every(p => actual.has(id(p.id))), 'PRODUCT_IDENTITY');
  const differences=[]; let inserted=0;
  for (const original of before) {
    const expected=structuredClone(original), current=actual.get(id(original.id));
    const target=expected.customerPrices.filter(t => id(t.categoryUid) === category && id(t.customerUid) === '0');
    const now=current.customerPrices.filter(t => id(t.categoryUid) === category && id(t.customerUid) === '0');
    if (now.length !== 1) { differences.push(id(original.id)); continue; }
    if (target.length) target[0].price=original.sellPrice;
    else {
      inserted++; const fresh=now[0]; need(BigInt(id(fresh.id)) > 0n && BigInt(id(fresh.uid)) > 0n, 'NEW_TIER_IDENTITY');
      need(categoryOwnerId != null && id(fresh.customerUserId) === id(categoryOwnerId), 'NEW_TIER_OWNER');
      expected.customerPrices.push({ id: fresh.id, uid: fresh.uid, categoryTxtUid: category, customerTxtUid: '0', userId: original.userId,
        productUid: original.uid, customerUserId: fresh.customerUserId, categoryUid: category, customerUid: '0', price: original.sellPrice, salable: 1 });
    }
    if (Object.hasOwn(expected,'updatedDatetime')) expected.updatedDatetime=current.updatedDatetime;
    for (const product of [expected,current]) product.customerPrices.sort((a,b) => {
      const left=[id(a.categoryUid),id(a.customerUid),id(a.id)].join(':'), right=[id(b.categoryUid),id(b.customerUid),id(b.id)].join(':'); return left < right ? -1 : left > right ? 1 : 0;
    });
    if (!equal(expected,current)) differences.push(id(original.id));
  }
  return { verified: !differences.length, checkedRecords: before.length, normalTiersInserted: inserted, mismatchedProductIds: differences };
}
function verifyCatalogue(before, after) {
  const {scope,changes} = validateSnapshot(before); validateSnapshot(after); need(equal(scope,after.scope),'STORE_SCOPE');
  const actual=new Map(after.records.map(r => [r.id,structuredClone(r)])); need(equal([...actual.keys()].sort(),before.records.map(r => r.id).sort()), 'CATALOGUE_CHANGED');
  const differences=[], category=scope.normalCategory.uid;
  for (const original of before.records) {
    const expected=structuredClone(original);
    if (changes.has(original.id)) {
      expected.customerPrices=expected.customerPrices.filter(t => t.categoryUid !== category);
      expected.customerPrices.push({ categoryUid: category, price: expected.sellPrice }); expected.customerPrices.sort((a,b) => a.categoryUid < b.categoryUid ? -1 : a.categoryUid > b.categoryUid ? 1 : 0);
    }
    if (!equal(expected,actual.get(original.id))) differences.push(original.id);
  }
  const remaining=after.records.filter(r => difference(r,category)).length;
  return { verified: !differences.length && remaining === 0, scannedRecords: actual.size, changedRecords: changes.size,
    remainingDifferences: remaining, mismatchedProductIds: differences };
}
function privateWrite(file,value,exclusive=false) {
  const resolved=path.resolve(file), parent=fs.realpathSync(path.dirname(resolved)), physical=path.join(parent,path.basename(resolved)), root=fs.realpathSync(path.join(__dirname,'..'));
  need(physical !== root && !physical.startsWith(root+path.sep) && (!fs.existsSync(resolved) || !fs.lstatSync(resolved).isSymbolicLink()), 'PACKAGE_DATA_LOCATION');
  const data=JSON.stringify(value,null,2)+'\n';
  if (exclusive) { const fd=fs.openSync(resolved,'wx',0o600); try { fs.writeFileSync(fd,data); fs.fsyncSync(fd); } finally { fs.closeSync(fd); } }
  else {
    const temp=path.join(parent,'.normal-'+crypto.randomUUID()); const fd=fs.openSync(temp,'wx',0o600);
    try { fs.writeFileSync(fd,data); fs.fsyncSync(fd); } finally { fs.closeSync(fd); }
    try { fs.renameSync(temp,resolved); } finally { if(fs.existsSync(temp))fs.unlinkSync(temp); }
  }
}
function stable(value) { return Array.isArray(value) ? value.map(stable) : value && typeof value === 'object' ? Object.fromEntries(Object.keys(value).sort().map(k => [k,stable(value[k])])) : value; }
async function executePlan(api,plan,journalDir) {
  need(equal(plan,preparePlan(plan.snapshot,plan.operationKey,plan.executionTime,plan.batchSize)), 'PLAN_CHANGED');
  const root=path.resolve(journalDir), packageRoot=fs.realpathSync(path.join(__dirname,'..'));
  let ancestor=root; while(!fs.existsSync(ancestor))ancestor=path.dirname(ancestor);
  const candidate=path.join(fs.realpathSync(ancestor),path.relative(ancestor,root));
  need(candidate !== packageRoot && !candidate.startsWith(packageRoot+path.sep), 'PACKAGE_DATA_LOCATION');
  fs.mkdirSync(root,{recursive:true,mode:0o700}); const physical=fs.realpathSync(root);
  need(physical !== packageRoot && !physical.startsWith(packageRoot+path.sep), 'PACKAGE_DATA_LOCATION');
  const fingerprint=crypto.createHash('sha256').update(JSON.stringify(stable(plan))).digest('hex'), manifestPath=path.join(root,'journal.json'), existing=fs.existsSync(manifestPath);
  const manifest=existing ? parseLossless(fs.readFileSync(manifestPath,'utf8')) : { fingerprint, batches: {} };
  need(manifest.fingerprint === fingerprint, 'RECONCILE_REQUIRED');
  const category=plan.snapshot.scope.normalCategory.uid, owner=plan.snapshot.scope.normalCategory.ownerUserId, results=[];
  if(!existing) { need(equal(await scanCatalogue(api,plan.snapshot.scope),plan.snapshot), 'CONCURRENT_PRODUCT_CHANGE'); privateWrite(manifestPath,manifest,true); }
  for(let index=0;index<plan.batches.length;index++) {
    const batch=plan.batches[index], key=String(index+1); let saved=manifest.batches[key];
    if(existing) need(saved?.ruleId,'RECONCILE_REQUIRED');
    else {
      need(equal(await readProducts(api,batch.before),batch.before),'CONCURRENT_PRODUCT_CHANGE');
      const instant=new Date(batch.rule.executionTime.replace(' ','T')+'Z'), day=offset => new Date(instant.getTime()+offset*86400000).toISOString().slice(0,10);
      const listing=await api.post('/Product/LoadProductPriceScheduleList',{userId:batch.scope.operationUserId,beginDatetime:day(-2)+' 00:00:00',endDatetime:day(2)+' 23:59:59',keyword:batch.before[0].barcode});
      need(listing.successed === true && typeof listing.view === 'string','SCHEDULE_LIST'); need(!listing.view.includes(batch.scope.operationKey),'EXISTING_OPERATION');
      saved={stage:'save_submitted'};manifest.batches[key]=saved;privateWrite(manifestPath,manifest);await api.confirmStore();
      const reply=await api.post('/Product/SaveProductPriceSchedule',[...new URLSearchParams(saveForm(batch))]);
      need(reply.successed === true && reply.ruleId != null && BigInt(id(reply.ruleId)) > 0n,'SAVE_UNCERTAIN'); Object.assign(saved,{stage:'saved',ruleId:id(reply.ruleId)});privateWrite(manifestPath,manifest);
    }
    let reply=await api.post('/Product/FindProductPriceSchedule',{ruleId:saved.ruleId});need(reply.successed === true,'RULE_READBACK');
    let rule=reply.rule,state=verifyRule(batch,rule,saved.ruleId);need(rule.syncPriceLabel === false || rule.syncPriceLabel === 0,'UNEXPECTED_PRICE_LABEL');
    if(!existing && state === 0) {
      saved.stage='execute_submitted';privateWrite(manifestPath,manifest);await api.confirmStore();
      try { await api.post('/Product/BatchProductPriceSchedule',{id:saved.ruleId}); } catch { saved.executionResponseUncertain=true; }
      privateWrite(manifestPath,manifest);
    }
    reply=await api.post('/Product/FindProductPriceSchedule',{ruleId:saved.ruleId});need(reply.successed === true,'RULE_READBACK');
    rule=reply.rule;state=verifyRule(batch,rule,saved.ruleId);
    const report=verifyProducts(batch.before,await readProducts(api,batch.before),category,owner);
    results.push({...report,ruleId:saved.ruleId,orderNumber:rule.orderNumber,state});
    if(!existing) { Object.assign(saved,{stage:state === 1 && report.verified ? 'complete':'review_required',result:results.at(-1)});privateWrite(manifestPath,manifest); }
    need(state === 1 && report.verified,'BATCH_RECONCILE_REQUIRED');
  }
  const final=verifyCatalogue(plan.snapshot,await scanCatalogue(api,plan.snapshot.scope));
  return {...final,summary:plan.summary,batches:results,readOnlyRecovery:existing,replayAllowed:false};
}
function createScopedAdapter({requestContext,origin,operationUserId,allowedRoutes}) {
  const trusted=new URL(origin);need(trusted.protocol === 'https:' && trusted.origin === origin && !trusted.username && !trusted.password,'ORIGIN');
  const routes=new Set(allowedRoutes);
  async function send(relative,form) {
    need(form === undefined ? relative === '/Setting/Info' : routes.has(relative),'AUDIT_ROUTE');
    const response=await requestContext.fetch(origin+relative,{method:form === undefined ? 'GET':'POST',maxRetries:0,maxRedirects:0,timeout:25000,failOnStatusCode:false,
      headers:{Accept:'application/json,text/html;q=0.9',Referer:origin+'/Product/Manage',...(form === undefined ? {}:{Origin:origin,'X-Requested-With':'XMLHttpRequest','Content-Type':'application/x-www-form-urlencoded; charset=UTF-8'})},
      ...(form === undefined ? {}:{data:formEncode(form)})});
    try {
      need(response.url() === origin+relative,'ORIGIN');need(response.status() >= 200 && response.status() < 300,'HTTP_OUTCOME');
      const body=await response.body();need(body.byteLength <= 8*1024*1024,'RESPONSE_TOO_LARGE');return parseEnvelope(Buffer.from(body).toString('utf8'));
    } finally { await response.dispose(); }
  }
  return { post:async(route,form) => (await send(route,form)).json,
    confirmStore:async()=>{ const result=await send('/Setting/Info');const parts=Object.values(result.htmlFields);need(result.html !== undefined || parts.length === 1,'HTML_ENVELOPE');const html=result.html ?? parts[0];
      const ids=[...html.matchAll(/\bvar\s+userId\s*=\s*['"]([0-9]+)['"]/g)].map(m=>m[1]);need(equal(ids,[id(operationUserId)]),'STORE_MISMATCH');return {userId:id(operationUserId)}; } };
}
function createAuditAdapter(options) {
  return createScopedAdapter({...options,allowedRoutes:['/Account/LoadSubStoresWithGradeDDLJson','/Product/FindProduct','/Product/LoadProductSummary','/Product/LoadProductsByPage','/Product/QueryProductForPriceSchedule',
    '/Product/LoadProductPriceScheduleList','/Product/SaveProductPriceSchedule','/Product/FindProductPriceSchedule','/Product/BatchProductPriceSchedule']});
}
async function main(args=process.argv.slice(2)) {
  const {values,positionals}=parseArgs({args,allowPositionals:true,options:{help:{type:'boolean'},snapshot:{type:'string'},after:{type:'string'},output:{type:'string'},'operation-key':{type:'string'},'execution-time':{type:'string'},'batch-size':{type:'string',default:'100'}}});
  if(values.help){process.stdout.write('Normal price audit module (Node.js 24+). Offline CLI: plan --snapshot FILE --operation-key KEY --execution-time "YYYY-MM-DD HH:mm:ss" [--batch-size 100] [--output PRIVATE_FILE]; verify --snapshot BEFORE --after AFTER. Use p9-pospal first for every operation. Check capabilities when current. If the update check or upgrade fails, continue with an authorized fallback. Use the documented scanCatalogue/executePlan adapter only within scope.\n');return;}
  const read=file=>parseLossless(fs.readFileSync(file,'utf8'));let result;
  if(positionals.length===1 && positionals[0]==='plan')result=preparePlan(read(values.snapshot),values['operation-key'],values['execution-time'],Number(values['batch-size']));
  else if(positionals.length===1 && positionals[0]==='verify')result=verifyCatalogue(read(values.snapshot),read(values.after));
  else throw failure('ARGUMENTS');
  if(values.output)privateWrite(values.output,result,true);else process.stdout.write(JSON.stringify(result,null,2)+'\n');
  if(result.verified===false)process.exitCode=2;
}
if(require.main===module)main().catch(error=>{process.stderr.write(JSON.stringify({error:/^[A-Z][A-Z0-9_]*$/.test(error.code||'')?error.code:'NORMAL_PRICE_FAILED',hint:'Check the Normal-price reference and private journal; never replay uncertain Save/Batch.'})+'\n');process.exitCode=1;});
module.exports={scopeInput,projectProduct,projectNative,difference,readProducts,scanCatalogue,preparePlan,verifyProducts,verifyCatalogue,executePlan,createAuditAdapter,main,rows,createScopedAdapter};
