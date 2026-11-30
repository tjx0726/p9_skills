'use strict';

const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const { isDeepStrictEqual } = require('node:util');
const { idString, parseLossless } = require('./games.cjs');
const { formEncode } = require('./direct.cjs');

function requireValue(condition, code) { if (!condition) { const e = new Error(code); e.code = code; throw e; } }
function money(value) {
  const text = String(value);
  requireValue(/^\d+(?:\.\d{1,2})?$/.test(text), 'PRICE_INPUT');
  const [whole, fraction = ''] = text.split('.');
  const result = BigInt(whole).toString() + '.' + fraction.padEnd(2, '0');
  requireValue(result.length <= 9, 'PRICE_INPUT');
  return result;
}
const cents = value => BigInt(money(value).replace('.', ''));
function uniqueIds(values) {
  requireValue(Array.isArray(values) && values.length > 0, 'SCOPE_INPUT');
  const result = values.map(idString);
  requireValue(new Set(result).size === result.length && result.every(v => BigInt(v) > 0n), 'SCOPE_INPUT');
  return result;
}
function preparePlan(source, scope, newPrice) {
  const { rule, items } = structuredClone(source);
  const ruleFields = ['id','userId','assignUserIds','timeType','executionType','executionTime','remark'];
  const itemFields = ['barcode','productUid','discount','oldSellPrice','presetPrice','sellPrice2','oldStock','oldBuyPrice','tmpIsCustomerDiscount','productCustomerPrices'];
  requireValue(isDeepStrictEqual(Object.keys(rule).sort(), ruleFields.sort()) && idString(rule.id) === '0', 'NEW_RULE_REQUIRED');
  const operation = idString(scope.operationUserId), stores = uniqueIds(scope.assignUserIds), categories = uniqueIds(scope.categoryUids);
  const expected = new Map(scope.products.map(p => [idString(p.uid), p.barcode]));
  requireValue(expected.size === scope.products.length && expected.size === items.length && expected.size > 0, 'PRODUCT_SCOPE');
  requireValue(idString(rule.userId) === operation && isDeepStrictEqual(rule.assignUserIds.map(idString).sort(), [...stores].sort()), 'STORE_SCOPE');
  requireValue(String(rule.timeType) === '0' && String(rule.executionType) === '0', 'IMMEDIATE_ONLY');
  requireValue(/^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$/.test(rule.executionTime), 'EXECUTION_TIME');
  requireValue(/^[A-Za-z0-9_-]{8,80}$/.test(scope.operationKey), 'OPERATION_KEY');
  const amount = money(newPrice), seen = new Set();
  for (const item of items) {
    requireValue(Object.keys(item).every(k => itemFields.includes(k)) && item.tmpIsCustomerDiscount === false, 'UNSUPPORTED_PRICE_ROW');
    const uid = idString(item.productUid);
    requireValue(expected.has(uid) && !seen.has(uid) && item.barcode === expected.get(uid), 'PRODUCT_SCOPE');
    seen.add(uid); item.productUid = uid;
    const old = cents(item.oldSellPrice); requireValue(old > 0n, 'OLD_PRICE_REQUIRED');
    const hundredthPercent = (2n * cents(amount) * 10000n + old) / (2n * old);
    item.discount = `${hundredthPercent / 100n}.${(hundredthPercent % 100n).toString().padStart(2, '0')}`.replace(/\.?0+$/, '');
    item.presetPrice = amount;
    const tiers = item.productCustomerPrices;
    requireValue(Array.isArray(tiers), 'MEMBER_SCHEMA');
    const ids = tiers.map(t => idString(t.customerCategoryUid));
    requireValue(new Set(ids).size === ids.length && categories.every(c => ids.includes(c)), 'MEMBER_SCOPE');
    for (const tier of tiers) {
      requireValue(isDeepStrictEqual(Object.keys(tier).sort(), ['customerCategoryUid','price','productUid'].sort()), 'MEMBER_SCHEMA');
      requireValue(idString(tier.productUid) === uid, 'MEMBER_SCOPE');
      tier.customerCategoryUid = idString(tier.customerCategoryUid); tier.productUid = uid;
      if (categories.includes(tier.customerCategoryUid)) tier.price = amount;
    }
  }
  requireValue(seen.size === expected.size, 'PRODUCT_SCOPE');
  Object.assign(rule, { id: '0', userId: operation, assignUserIds: stores, timeType: '0', executionType: '0' });
  if (!rule.remark.includes(scope.operationKey)) rule.remark = (rule.remark + ` [${scope.operationKey}]`).trim();
  return { schemaVersion: 1, rule, productDiscounts: items, beforeItems: structuredClone(source.items),
    scope: { ...structuredClone(scope), operationUserId: operation, assignUserIds: stores, categoryUids: categories,
      products: [...expected].map(([uid, barcode]) => ({ uid, barcode })) }, price: amount };
}
function saveForm(plan) {
  const fields = [];
  for (const [key, value] of Object.entries(plan.rule)) {
    if (key === 'assignUserIds') for (const id of value) fields.push(['rule[assignUserIds][]', idString(id)]);
    else fields.push([`rule[${key}]`, String(value)]);
  }
  fields.push(['productDiscounts', JSON.stringify(plan.productDiscounts)]);
  return formEncode(fields);
}
function verifyRule(plan, rule, ruleId) {
  requireValue(idString(rule.id) === idString(ruleId) && idString(rule.userId) === plan.scope.operationUserId, 'RULE_IDENTITY');
  requireValue(isDeepStrictEqual(rule.assignUserIds.map(idString).sort(), [...plan.scope.assignUserIds].sort()), 'RULE_STORE_SCOPE');
  requireValue(String(rule.executionType) === '0' && rule.remark.includes(plan.scope.operationKey), 'RULE_SCOPE');
  requireValue(rule.products.length === plan.productDiscounts.length, 'RULE_PRODUCT_SCOPE');
  const actual = new Map(rule.products.map(p => [idString(p.productTxtUid ?? p.productUid), p]));
  requireValue(actual.size === rule.products.length, 'RULE_PRODUCT_SCOPE');
  for (const wanted of plan.productDiscounts) {
    const row = actual.get(wanted.productUid);
    requireValue(row && money(row.presetPrice) === money(wanted.presetPrice), 'RULE_PRICE');
    const values = row.productCustomerPrices.map(t => [idString(t.customerCategoryTxtUid ?? t.customerCategoryUid), money(t.price)]).sort();
    const expected = wanted.productCustomerPrices.map(t => [idString(t.customerCategoryUid), money(t.price)]).sort();
    requireValue(new Set(values.map(t => t[0])).size === values.length && isDeepStrictEqual(values, expected), 'RULE_MEMBER_PRICE');
  }
  requireValue(Number.isInteger(rule.state) && [0, 1].includes(rule.state), 'RULE_STATE');
  return rule.state;
}
function verifyBaseline(plan, products) {
  const expected = new Set(plan.scope.assignUserIds.flatMap(store => plan.scope.products.map(p => `${store}:${p.uid}`))), seen = new Set();
  const old = new Map(plan.beforeItems.map(p => [idString(p.productUid), p]));
  for (const product of products) {
    const store = idString(product.userId), uid = idString(product.uid);
    requireValue([...plan.scope.assignUserIds, plan.scope.operationUserId].includes(store) && old.has(uid), 'BASELINE_SCOPE');
    if (!plan.scope.assignUserIds.includes(store)) continue;
    const key = `${store}:${uid}`; requireValue(!seen.has(key), 'BASELINE_SCOPE'); seen.add(key);
    const source = old.get(uid);
    requireValue(product.barcode === source.barcode && money(product.sellPrice) === money(source.oldSellPrice) && money(product.sellPrice2) === money(source.sellPrice2), 'CONCURRENT_PRICE_CHANGE');
    const tiers = product.customerPrices.filter(t => idString(t.customerUid ?? '0') === '0').map(t => [idString(t.categoryUid), money(t.price)]).sort();
    const wanted = source.productCustomerPrices.map(t => [idString(t.customerCategoryUid), money(t.price)]).sort();
    requireValue(isDeepStrictEqual(tiers, wanted), 'CONCURRENT_MEMBER_PRICE_CHANGE');
  }
  requireValue(isDeepStrictEqual([...seen].sort(), [...expected].sort()), 'BASELINE_INCOMPLETE');
}
function verifyProducts(plan, before, after) {
  requireValue(before.length === after.length, 'READBACK_INCOMPLETE');
  const actual = new Map(after.map(p => [idString(p.id), structuredClone(p)]));
  requireValue(actual.size === after.length && before.every(p => actual.has(idString(p.id))), 'READBACK_IDENTITY');
  const allowed = new Set(plan.scope.products.map(p => p.uid)), differences = [];
  let changed = 0;
  for (const original of before) {
    requireValue(allowed.has(idString(original.uid)) && [...plan.scope.assignUserIds, plan.scope.operationUserId].includes(idString(original.userId)), 'BASELINE_SCOPE');
    const expected = structuredClone(original), current = actual.get(idString(original.id));
    if (plan.scope.assignUserIds.includes(idString(original.userId))) {
      changed++; expected.sellPrice = Number(plan.price);
      for (const tier of expected.customerPrices) if (plan.scope.categoryUids.includes(idString(tier.categoryUid)) && idString(tier.customerUid ?? '0') === '0') tier.price = Number(plan.price);
      for (const timing of expected.ProductTimingRuleList || []) if (['id','uid','userId','productUid'].every(k => String(timing[k]) === '0') && timing.atLeastMinutes === 0 && timing.excessMinutes === 0 && timing.excessAmount === original.sellPrice) timing.excessAmount = Number(plan.price);
      if (Object.hasOwn(expected, 'updatedDatetime')) expected.updatedDatetime = current.updatedDatetime;
    }
    const sortTiers = list => list.sort((a,b) => `${idString(a.categoryUid)}:${idString(a.customerUid ?? '0')}:${idString(a.id)}`.localeCompare(`${idString(b.categoryUid)}:${idString(b.customerUid ?? '0')}:${idString(b.id)}`));
    sortTiers(expected.customerPrices); sortTiers(current.customerPrices);
    if (!isDeepStrictEqual(expected, current)) differences.push(idString(original.id));
  }
  requireValue(changed === plan.scope.assignUserIds.length * plan.scope.products.length, 'READBACK_INCOMPLETE');
  return { verified: !differences.length, checkedRecords: before.length, affectedRecords: changed, mismatchedProductIds: differences };
}
function stable(value) { return Array.isArray(value) ? value.map(stable) : value && typeof value === 'object' ? Object.fromEntries(Object.keys(value).sort().map(k => [k, stable(value[k])])) : value; }
function writeJournal(file, value, exclusive = false) {
  const fd = fs.openSync(file, exclusive ? 'wx' : 'w', 0o600);
  try { fs.writeFileSync(fd, JSON.stringify(value, null, 2) + '\n'); fs.fsyncSync(fd); } finally { fs.closeSync(fd); }
}
async function executePlan(api, plan, seeds, journalPath) {
  const file = path.resolve(journalPath), root = path.resolve(__dirname, '..');
  requireValue(file !== root && !file.startsWith(root + path.sep), 'PACKAGE_DATA_LOCATION');
  const fingerprint = crypto.createHash('sha256').update(JSON.stringify(stable(plan))).digest('hex');
  if (fs.existsSync(file)) {
    const saved = parseLossless(fs.readFileSync(file, 'utf8'));
    requireValue(saved.fingerprint === fingerprint && saved.ruleId, 'RECONCILE_REQUIRED');
    const rule = await api.readRule(saved.ruleId), state = verifyRule(plan, rule, saved.ruleId);
    const report = verifyProducts(plan, saved.before, await api.readProducts(saved.before));
    return { ...report, ruleId: saved.ruleId, orderNumber: rule.orderNumber, state, readOnlyRecovery: true, replayAllowed: false, executed: state === 1 && report.verified };
  }
  const before = await api.readProducts(seeds); verifyBaseline(plan, before);
  const instant = new Date(plan.rule.executionTime.replace(' ', 'T') + 'Z');
  const day = offset => new Date(instant.getTime() + offset * 86400000).toISOString().slice(0,10);
  const listing = await api.post('/Product/LoadProductPriceScheduleList', { userId: plan.scope.operationUserId, beginDatetime: day(-2) + ' 00:00:00', endDatetime: day(2) + ' 23:59:59', keyword: plan.productDiscounts[0].barcode });
  requireValue(listing.successed === true && typeof listing.view === 'string', 'SCHEDULE_LIST');
  requireValue(!listing.view.includes(plan.scope.operationKey), 'EXISTING_OPERATION');
  const journal = { fingerprint, stage: 'save_submitted', before }; writeJournal(file, journal, true);
  try {
    await api.confirmStore();
    const reply = await api.post('/Product/SaveProductPriceSchedule', [...new URLSearchParams(saveForm(plan))]);
    requireValue(reply.successed === true && reply.ruleId != null, 'SAVE_UNCERTAIN');
    Object.assign(journal, { stage: 'saved', ruleId: idString(reply.ruleId) }); writeJournal(file, journal);
    let rule = await api.readRule(journal.ruleId), state = verifyRule(plan, rule, journal.ruleId);
    if (state === 0) {
      journal.stage = 'execute_submitted'; writeJournal(file, journal); await api.confirmStore();
      try { const reply = await api.post('/Product/BatchProductPriceSchedule', { id: journal.ruleId }); journal.acknowledged = reply.successed === true; }
      catch { journal.executionResponseUncertain = true; }
      writeJournal(file, journal);
    }
    rule = await api.readRule(journal.ruleId); state = verifyRule(plan, rule, journal.ruleId);
    const report = verifyProducts(plan, before, await api.readProducts(before));
    journal.stage = state === 1 && report.verified ? 'complete' : 'review_required'; writeJournal(file, journal);
    return { ...report, ruleId: journal.ruleId, orderNumber: rule.orderNumber, state, executed: journal.stage === 'complete', replayAllowed: false };
  } catch (error) { journal.reconcileRequired = true; writeJournal(file, journal); throw error; }
}

module.exports = { preparePlan, saveForm, verifyRule, verifyBaseline, verifyProducts, executePlan };
