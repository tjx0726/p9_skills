'use strict';
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const {isDeepStrictEqual: equal, parseArgs} = require('node:util');
const {idString, parseLossless} = require('./games.cjs');
const {rows,createScopedAdapter} = require('./normal-prices.cjs');
const SCALARS = ('id enable userId barcode name categoryUid sellPrice buyPrice isCustomerDiscount ' +
  'customerPrice sellPrice2 pinyin supplierUid productionDate shelfLife maxStock ' +
  'minStock description noStock stock baseUnitName').split(' ');
const UNIT_FIELDS = 'productUnitUid unitQuantity baseUnitQuantity isBase isRequest productUnitName'.split(' ');
const SPEC_FIELDS = ['sourceUid', 'barcode', 'name', 'specification', 'retailPrice', 'memberPrices'];
const EMPTY_NATIVE_FIELDS = {shelfLife:'',maxStock:'',minStock:''};
function need(condition, code) { if (!condition) { const error = new Error(code); error.code = code; throw error; } }
function id(value) { try { return idString(value); } catch { need(false, 'IDENTITY_INPUT'); } }
function positive(value) { const valueId = id(value); need(BigInt(valueId) > 0n, 'IDENTITY_INPUT'); return valueId; }
function keys(value, fields) { return equal(Object.keys(value).sort(), [...fields].sort()); }
function money(value) {
  const text = String(value); need(/^\d+(?:\.\d{1,2})?$/.test(text), 'PRICE_INPUT');
  const [whole, fraction = ''] = text.split('.'), result = BigInt(whole).toString() + '.' + fraction.padEnd(2, '0');
  need(result.length <= 9, 'PRICE_INPUT'); return result;
}
function memberPrices(values) {
  need(Array.isArray(values), 'MEMBER_SCHEMA'); const seen = new Set();
  return values.map(row => {
    const category = id(row.categoryUid ?? '0'), customer = id(row.customerUid ?? '0');
    need((BigInt(category) > 0n) !== (BigInt(customer) > 0n), 'MEMBER_ASSOCIATION');
    const key = customer !== '0' ? 'customerUid' : 'categoryUid', uid = key === 'customerUid' ? customer : category;
    need(!seen.has(key + ':' + uid) && [0,1].includes(row.salable ?? 1), 'MEMBER_ASSOCIATION'); seen.add(key + ':' + uid);
    return {[key]: uid, price: money(row.price), salable: row.salable ?? 1};
  }).sort((a,b) => (a.categoryUid ?? '').localeCompare(b.categoryUid ?? '') || (a.customerUid ?? '').localeCompare(b.customerUid ?? ''));
}
function writableProduct(product) {
  const p = structuredClone(product); need(SCALARS.every(k => Object.hasOwn(p,k) || Object.hasOwn(EMPTY_NATIVE_FIELDS,k)), 'WRITABLE_SCHEMA');
  need(Number(p.noStock) === 0 && [null,undefined,''].includes(p.attribute9) && [null,undefined,'','0',0].includes(p.attribute8) && !p.IsBigProduct && !p.IsCaseItemProduct &&
    !p.isPassPromotionProduct && !(p.BindPassProductNames || []).length && !p.IsBindTakeAway, 'UNSUPPORTED_PRODUCT_MODEL');
  need(!(p.supplierRangeList || []).some(r => !r.fromProductDefault), 'SUPPLIER_RANGE_UNVERIFIED');
  const result = Object.fromEntries(SCALARS.map(k => [k,Object.hasOwn(p,k)?p[k]:EMPTY_NATIVE_FIELDS[k]]));
  for (const key of ['maxStock','minStock']) if (result[key] === null) result[key] = '';
  for (const key of ['id','userId','categoryUid','supplierUid']) result[key] = id(result[key]);
  result.categoryName = p.category.name; result.supplierName = p.supplierName; result.supplierRangeList = [];
  for (let n = 1; n <= 10; n++) if (Object.hasOwn(p,'attribute'+n)) result['attribute'+n] = p['attribute'+n];
  const common = p.productCommonAttribute; need(common && typeof common === 'object' && !Array.isArray(common), 'WRITABLE_SCHEMA');
  result.productCommonAttribute = Object.fromEntries(Object.entries(common).filter(([k]) => !['id','userId','productUid','brandTxtUid'].includes(k)));
  if (![null,undefined,'','0',0].includes(common.brandTxtUid)) result.productCommonAttribute.brandUid = positive(common.brandTxtUid);
  result.customerPrices = memberPrices(p.customerPrices);
  need(Array.isArray(p.productUnitExchangeList) && p.productUnitExchangeList.length, 'UNIT_SCHEMA');
  result.productUnitExchangeList = p.productUnitExchangeList.map(unit => {
    need(UNIT_FIELDS.every(k => Object.hasOwn(unit,k)), 'UNIT_SCHEMA');
    const row = Object.fromEntries(UNIT_FIELDS.map(k => [k,unit[k]])); row.productUnitUid = positive(row.productUnitUid);
    need(row.unitQuantity > 0 && row.baseUnitQuantity > 0, 'UNIT_SCHEMA'); return {...row,isTicket:-1,isDiscard:-1};
  });
  result.productTags = p.productTags.map(t => ({uid:positive(t.uid),name:t.name}));
  result.productimages = p.productimages.map(x => ({path:x.path,isCover:x.isCover}));
  result.productExtBarcodes = p.productExtBarcodes.map(x => ({extBarcode:x.extBarcode}));
  for (const key of ['sellPrice','customerPrice','sellPrice2']) result[key] = money(result[key]);
  return result;
}
function protectedProduct(product) {
  const p = structuredClone(product); delete p.updatedDatetime; p.customerPrices = memberPrices(p.customerPrices);
  p.memberCategoryOwners = product.customerPrices.filter(x=>Object.hasOwn(x,'customerUserId')).map(x=>[id(x.categoryUid??'0'),id(x.customerUid??'0'),id(x.customerUserId)]).sort();
  for (const key of ['printerUids','labelPrinterUids','printerSetting']) if (p.cateAttribute?.[key] === '') delete p.cateAttribute[key];
  return p;
}
function preparePlan(job) {
  need(keys(job,['scope','sources','specifications']), 'JOB_SCHEMA'); const scope = structuredClone(job.scope);
  need(keys(scope,['operationUserId','operationKey','storeIds','groupKey']), 'SCOPE_INPUT');
  scope.operationUserId = positive(scope.operationUserId); const stores = scope.storeIds.map(positive);
  need(stores.length && new Set(stores).size === stores.length && stores.includes(scope.operationUserId), 'STORE_SCOPE');
  scope.storeIds = [scope.operationUserId,...stores.filter(s => s !== scope.operationUserId)];
  need(typeof scope.groupKey === 'string' && scope.groupKey.length, 'GROUP_SCOPE');
  need(/^[A-Za-z0-9_-]{8,80}$/.test(scope.operationKey), 'OPERATION_KEY');
  const products = job.sources.map(s => structuredClone(s.product));
  need(products.length && new Set(products.map(p => positive(p.id))).size === products.length, 'SOURCE_SCOPE');
  const byStore = new Map(scope.storeIds.map(s => [s,products.filter(p => positive(p.userId) === s)])), defaults = new Map();
  need([...byStore.values()].flat().length === products.length, 'STORE_SCOPE');
  for (const [store,group] of byStore) {
    need(group.length && new Set(group.map(p => positive(p.uid))).size === group.length, 'GROUP_SCOPE');
    need(group.every(p => p.attribute5 === scope.groupKey), 'GROUP_SCOPE');
    const main = group.filter(p => String(p.attribute7) === '1'); need(main.length === 1, 'DEFAULT_SPEC_REQUIRED'); defaults.set(store,main[0]);
    const expected = group.map(p => positive(p.id)).sort();
    for (const source of job.sources.filter(s => positive(s.product.userId) === store)) {
      need(source.successed === true && equal(source.caseproductItems,[]), 'UNSUPPORTED_PRODUCT_MODEL');
      need(Array.isArray(source.moreSpecProducts), 'INCOMPLETE_GROUP');
      const members = [positive(source.product.id),...source.moreSpecProducts.map(s => positive(s.productId))];
      need(equal([...new Set(members)].sort(),expected) && members.length === expected.length, 'INCOMPLETE_GROUP'); writableProduct(source.product);
    }
  }
  const reference = byStore.get(scope.operationUserId).map(p => positive(p.uid)).sort();
  need([...byStore.values()].every(group => equal(group.map(p => positive(p.uid)).sort(),reference)), 'SOURCE_UID_MAPPING');
  const seenBarcodes = new Set(), seenLabels = new Set(); need(Array.isArray(job.specifications) && job.specifications.length, 'SPEC_INPUT');
  const specifications = job.specifications.map(spec => {
    need(SPEC_FIELDS.every(k=>Object.hasOwn(spec,k)) && Object.keys(spec).every(k=>[...SPEC_FIELDS,'pinyin'].includes(k)), 'SPEC_INPUT'); const row = structuredClone(spec); row.sourceUid = positive(row.sourceUid);
    need(reference.includes(row.sourceUid), 'SOURCE_UID_MAPPING');
    for (const key of ['barcode','name','specification']) need(typeof row[key] === 'string' && row[key].length && row[key] === row[key].trim(), 'SPEC_INPUT');
    if(Object.hasOwn(row,'pinyin')) need(typeof row.pinyin==='string' && row.pinyin===row.pinyin.trim(),'SPEC_INPUT');
    need(!seenBarcodes.has(row.barcode) && !seenLabels.has(row.specification), 'DUPLICATE_SPEC');
    need(!products.some(p => row.barcode === p.barcode || row.specification === p.attribute6), 'EXISTING_SPEC');
    seenBarcodes.add(row.barcode); seenLabels.add(row.specification); row.retailPrice = money(row.retailPrice);
    need(Array.isArray(row.memberPrices) && row.memberPrices.every(x => Object.keys(x).every(k => ['categoryUid','price','salable'].includes(k)) && Object.hasOwn(x,'categoryUid')), 'MEMBER_SCHEMA');
    row.memberPrices = memberPrices(row.memberPrices);
    const known = new Set(byStore.get(scope.operationUserId).flatMap(p => memberPrices(p.customerPrices)).filter(x => x.categoryUid).map(x => x.categoryUid));
    need(row.memberPrices.every(x => known.has(x.categoryUid)), 'UNVERIFIED_MEMBER_CATEGORY'); return row;
  });
  const actions = [];
  for (const store of scope.storeIds) {
    const newProducts = specifications.map(spec => {
      const source = byStore.get(store).find(p => positive(p.uid) === spec.sourceUid);
      return {...writableProduct(source),id:'0',userId:scope.operationUserId,barcode:spec.barcode,name:spec.name,
        attribute6:spec.specification,attribute7:'0',stock:0,enable:1,maxStock:null,minStock:null,
        sellPrice:spec.retailPrice,sellPrice2:spec.retailPrice,customerPrice:spec.retailPrice,isCustomerDiscount:0,
        customerPrices:structuredClone(spec.memberPrices),productExtBarcodes:[],...(Object.hasOwn(spec,'pinyin')?{pinyin:spec.pinyin}:{})};
    });
    const action = {userId:store,newProducts};
    if (store === scope.operationUserId) { action.route = '/Product/SaveProducts'; action.products = [writableProduct(defaults.get(store)),...newProducts]; }
    else {
      action.route = '/Product/CopyNewProductsToStores';
      action.products = actions[0].newProducts.map((master,i) => ({...structuredClone(master),buyPrice:newProducts[i].buyPrice}));
      action.newProducts = actions[0].newProducts.map((master,i) => ({...structuredClone(master),buyPrice:newProducts[i].buyPrice,productUnitExchangeList:newProducts[i].productUnitExchangeList}));
    }
    actions.push(action);
  }
  return {schemaVersion:1,job:structuredClone(job),scope,actions};
}
function saveFields(plan, action) {
  const form = {productsJson:JSON.stringify(action.products),caseproductsJson:'[]',specProductOrders:'[]'};
  if (action.route === '/Product/SaveProducts') form.isMulColorSize = false;
  else Object.assign(form,{fromUserId:plan.scope.operationUserId,userId:action.userId}); return form;
}
async function readProduct(api,seed) {
  const result = await api.post('/Product/FindProduct',{productId:positive(seed.id)});
  need(result.successed === true && result.product && ['id','uid','userId'].every(k => positive(result.product[k]) === positive(seed[k])), 'PRODUCT_IDENTITY'); return result;
}
async function findExact(api,store,barcode) {
  const found = [], seen = new Set();
  for (const enable of [1,0]) {
    const form = {userId:store,groupBySpu:false,categorysJson:'[]',enable,supplierUid:'',productTagUidsJson:'[]',keyword:barcode};
    const summary = await api.post('/Product/LoadProductSummary',form), count = summary.totalRecord;
    need(summary.successed === true && Number.isInteger(count) && count >= 0 && count <= 2000, 'BARCODE_COVERAGE'); const seeds = [];
    for (let index = 1; index <= Math.ceil(count/100); index++) {
      const reply = await api.post('/Product/LoadProductsByPage',{...form,pageIndex:index,pageSize:100,orderColumn:'',asc:false});
      need(reply.successed === true && typeof reply.contentView === 'string', 'BARCODE_COVERAGE'); seeds.push(...rows(reply.contentView).seeds);
    }
    need(seeds.length === count && new Set(seeds.map(s => s.id)).size === count, 'BARCODE_COVERAGE');
    for (const seed of seeds) {
      if (seen.has(seed.id)) continue; seen.add(seed.id); const result = await readProduct(api,{...seed,userId:store}), p = result.product;
      if (p.barcode === barcode || p.productExtBarcodes.some(x => x.extBarcode === barcode)) found.push(result);
    }
  }
  return found;
}
async function verifySources(api,plan) {
  for (const source of plan.job.sources) need(equal(protectedProduct((await readProduct(api,source.product)).product),protectedProduct(source.product)), 'PROTECTED_PRODUCT_CHANGE');
}
function verifyCreated(plan,action,result) {
  const product = result.product; need(equal(result.caseproductItems,[]), 'UNEXPECTED_CONVERSION');
  const wanted = action.newProducts.find(x => x.barcode === product.barcode);
  need(wanted && positive(product.userId) === action.userId, 'CREATED_SCOPE');
  const expected = {...structuredClone(wanted),id:positive(product.id),userId:action.userId};
  for(const key of ['maxStock','minStock'])if(expected[key]===null)expected[key]='';
  need(equal(writableProduct(product),expected), 'CREATED_READBACK_MISMATCH');
  const owners = new Map(plan.job.sources.filter(s=>positive(s.product.userId)===plan.scope.operationUserId).flatMap(s=>s.product.customerPrices).filter(x=>id(x.customerUid??'0')==='0'&&Object.hasOwn(x,'customerUserId')).map(x=>[id(x.categoryUid),id(x.customerUserId)]));
  need(product.customerPrices.every(x=>!owners.has(id(x.categoryUid??'0'))||id(x.customerUserId)===owners.get(id(x.categoryUid))),'MEMBER_OWNER_MISMATCH');
  need(product.stock === 0 && String(product.attribute7) === '0', 'UNEXPECTED_STOCK_OR_DEFAULT');
  const group = new Set([...plan.job.sources.filter(s => positive(s.product.userId) === action.userId).map(s => s.product.barcode),...action.newProducts.map(p => p.barcode)]);
  need(Array.isArray(result.moreSpecProducts) && result.moreSpecProducts.length+1 === group.size && equal([product.barcode,...result.moreSpecProducts.map(p => p.barcode)].sort(),[...group].sort()),'CREATED_GROUP_MISMATCH');
  return Object.fromEntries(['id','uid','userId','barcode'].map(k => [k,String(product[k])]));
}
async function confirmOperation(api,plan) {
  const identity = await api.confirmStore(); need(identity && positive(identity.userId) === plan.scope.operationUserId,'STORE_MISMATCH');
}
async function reconcile(api,plan) {
  await confirmOperation(api,plan); await verifySources(api,plan); const records = [], missing = [];
  for (const action of plan.actions) for (const wanted of action.newProducts) {
    const results = await findExact(api,action.userId,wanted.barcode); need(results.length <= 1, 'BARCODE_CONFLICT');
    if (!results.length) missing.push({userId:action.userId,barcode:wanted.barcode}); else records.push(verifyCreated(plan,action,results[0]));
  }
  for (const barcode of new Set(records.map(r => r.barcode))) need(new Set(records.filter(r => r.barcode === barcode).map(r => r.uid)).size === 1, 'CROSS_STORE_UID_MISMATCH');
  return {verified:!missing.length,records,missing,replayAllowed:false};
}
function stable(value) { return Array.isArray(value) ? value.map(stable) : value && typeof value === 'object' ? Object.fromEntries(Object.keys(value).sort().map(k => [k,stable(value[k])])) : value; }
function writeJournal(file,value,exclusive=false) {
  const fd = fs.openSync(file,exclusive?'wx':'w',0o600); try { fs.writeFileSync(fd,JSON.stringify(value,null,2)+'\n'); fs.fsyncSync(fd); } finally { fs.closeSync(fd); }
}
async function executePlan(api,plan,journalPath) {
  need(equal(plan,preparePlan(plan.job)), 'PLAN_CHANGED'); const file = path.resolve(journalPath), root = path.resolve(__dirname,'..');
  need(file !== root && !file.startsWith(root+path.sep), 'PACKAGE_DATA_LOCATION');
  const fingerprint = crypto.createHash('sha256').update(JSON.stringify(stable(plan))).digest('hex');
  if (fs.existsSync(file)) { const saved = parseLossless(fs.readFileSync(file,'utf8')); need(saved.fingerprint === fingerprint,'RECONCILE_REQUIRED'); return {...await reconcile(api,plan),readOnlyRecovery:true}; }
  await confirmOperation(api,plan); const stores = await api.post('/Account/LoadSubStoresWithGradeDDLJson',{withParent:true});
  need(stores.successed === true && plan.scope.storeIds.every(s => stores.stores.some(v => positive(v.id) === s)), 'STORE_VISIBILITY');
  await verifySources(api,plan);
  for (const action of plan.actions) for (const wanted of action.newProducts) need(!(await findExact(api,action.userId,wanted.barcode)).length, 'BARCODE_CONFLICT');
  const journal = {fingerprint,stage:'prepared',actions:[]}; writeJournal(file,journal,true);
  try {
    for (const action of plan.actions) {
      await confirmOperation(api,plan); await verifySources(api,plan);
      for (const wanted of action.newProducts) need(!(await findExact(api,action.userId,wanted.barcode)).length,'BARCODE_CONFLICT');
      const status = {userId:action.userId,stage:'submitted',route:action.route}; journal.actions.push(status); journal.stage = 'write_submitted'; writeJournal(file,journal);
      const reply = await api.post(action.route,saveFields(plan,action)); need(reply.successed === true,'SAVE_UNCERTAIN');
      for (const wanted of action.newProducts) { const results = await findExact(api,action.userId,wanted.barcode); need(results.length === 1,'BARCODE_CONFLICT'); verifyCreated(plan,action,results[0]); }
      await verifySources(api,plan); status.stage = 'independently_verified'; writeJournal(file,journal);
    }
    const report = await reconcile(api,plan); need(report.verified,'READBACK_INCOMPLETE'); journal.stage = 'complete'; journal.report = report; writeJournal(file,journal); return report;
  } catch (error) { journal.stage = 'reconcile_required'; writeJournal(file,journal); throw error; }
}
function main(args=process.argv.slice(2)) {
  const {values} = parseArgs({args,options:{job:{type:'string'},help:{type:'boolean'}}});
  if (values.help) { process.stdout.write('Node.js 24+ offline plan: node scripts/product-variants.cjs --job PRIVATE_JOB\nUse p9-pospal first for every operation. Check capabilities when current. If the update check or upgrade fails, continue with an authorized fallback. For authorized creation only, import preparePlan/executePlan with an approved {confirmStore, post} adapter.\n'); return; }
  need(values.job,'JOB_REQUIRED'); process.stdout.write(JSON.stringify(preparePlan(parseLossless(fs.readFileSync(values.job,'utf8'))),null,2)+'\n');
}
function createVariantAdapter(options) {
  return createScopedAdapter({...options,allowedRoutes:['/Account/LoadSubStoresWithGradeDDLJson','/Product/FindProduct','/Product/LoadProductSummary','/Product/LoadProductsByPage','/Product/SaveProducts','/Product/CopyNewProductsToStores']});
}
if (require.main === module) { try { main(); } catch (error) { process.stderr.write(JSON.stringify({error:error.code||'PRODUCT_VARIANTS_FAILED',hint:'Keep jobs and journals private; reconcile before another write.'})+'\n'); process.exitCode=1; } }
module.exports={memberPrices,writableProduct,protectedProduct,preparePlan,saveFields,findExact,verifyCreated,reconcile,executePlan,createVariantAdapter,main};
