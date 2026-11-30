'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { spawnSync } = require('node:child_process');
const p = require('../scripts/price-schedule.cjs');
const fixture = JSON.parse(fs.readFileSync(path.join(__dirname, 'price-schedule-fixtures.json'), 'utf8'));
const plan = () => p.preparePlan(fixture.source, fixture.scope, fixture.price);

class Service {
  constructor(options = {}) { this.options = options; this.products = structuredClone(fixture.before); this.calls = []; this.rule = null; }
  async confirmStore() { this.calls.push('confirm'); }
  async readProducts() {
    this.calls.push('products');
    if (this.options.concurrent) this.products[1].customerPrices[0].price = 15;
    return structuredClone(this.products);
  }
  async readRule(ruleId) { assert.equal(ruleId, '900'); this.calls.push('rule'); return structuredClone(this.rule); }
  async post(route, form) {
    this.calls.push(route);
    if (route.endsWith('LoadProductPriceScheduleList')) return { successed: true, view: this.options.duplicate ? 'existing test-price-operation-01' : '<table></table>' };
    if (route.endsWith('SaveProductPriceSchedule')) {
      const fields = new URLSearchParams(form);
      assert.deepEqual(fields.getAll('rule[assignUserIds][]'), ['101','102']);
      assert.equal(fields.get('rule[userId]'), '100');
      const items = JSON.parse(fields.get('productDiscounts'));
      this.rule = { id: 900, userId: 100, assignUserIds: ['101','102'], executionType: 0, remark: fields.get('rule[remark]'),
        state: 0, orderNumber: 'TEST-SCHEDULE', products: items.map(row => ({ productTxtUid: row.productUid, presetPrice: Number(row.presetPrice),
          productCustomerPrices: row.productCustomerPrices.map(t => ({ customerCategoryTxtUid: t.customerCategoryUid, price: Number(t.price) })) })) };
      if (this.options.save_timeout) throw Object.assign(new Error('synthetic'), { code: 'TRANSPORT_OR_RESPONSE' });
      return { successed: true, ruleId: 900 };
    }
    if (route.endsWith('BatchProductPriceSchedule')) {
      if (!this.options.execute_before_timeout) {
        this.rule.state = 1;
        for (const product of this.products) {
          if (!fixture.scope.assignUserIds.includes(String(product.userId))) continue;
          product.sellPrice = 17; product.updatedDatetime = 'after'; product.ProductTimingRuleList[0].excessAmount = 17;
          for (const tier of product.customerPrices) if (fixture.scope.categoryUids.includes(tier.categoryUid)) tier.price = 17;
          if (this.options.stock_side_effect) product.stock++;
        }
      }
      if (this.options.execute_timeout || this.options.execute_before_timeout) throw Object.assign(new Error('synthetic'), { code: 'TRANSPORT_OR_RESPONSE' });
      return { successed: true };
    }
    throw new Error('Unexpected synthetic route');
  }
}
async function runExecution(options = {}) {
  const service = new Service(options), directory = fs.mkdtempSync(path.join(os.tmpdir(), 'p9-price-fake-'));
  const file = path.join(directory, 'journal.json');
  const run = async () => { try { return await p.executePlan(service, plan(), fixture.before, file); } catch (e) { return { error: e.code }; } };
  try {
    const first = await run(), second = await run();
    return { first, second, writes: service.calls.filter(c => c.endsWith('SaveProductPriceSchedule') || c.endsWith('BatchProductPriceSchedule')) };
  } finally { fs.rmSync(directory, { recursive: true, force: true }); }
}

test('price plan preserves non-target tiers and exact IDs and uses bracket-array wire fields', () => {
  const result = plan(), item = result.productDiscounts[0];
  assert.equal(item.presetPrice, '17.00'); assert.equal(item.discount, '106.25');
  assert.deepEqual(item.productCustomerPrices.map(t => t.price), ['17.00','17.00','17.00','12']);
  assert.equal(fixture.source.items[0].presetPrice, '16.00');
  const form = new URLSearchParams(p.saveForm(result));
  assert.deepEqual(form.getAll('rule[assignUserIds][]'), ['101','102']);
  assert.equal(JSON.parse(form.get('productDiscounts'))[0].productUid, '9223372036854775801');
  assert.equal(p.preparePlan(fixture.source, fixture.scope, '16').productDiscounts[0].discount, '100');
  assert.equal(p.preparePlan(fixture.source, fixture.scope, '0').productDiscounts[0].discount, '0');
});

test('scope changes, unsupported cost/discount/scheduled rows and malformed amounts stop before writes', () => {
  for (const mutate of [s => s.rule.assignUserIds.push('999'), s => s.items.push(structuredClone(s.items[0])),
    s => { s.items[0].tmpIsCustomerDiscount = true; }, s => s.items[0].productCustomerPrices.shift(),
    s => { s.items[0].presetBuyPrice = '99'; }, s => { s.rule.timeType = '1'; }]) {
    const source = structuredClone(fixture.source); mutate(source); assert.throws(() => p.preparePlan(source, fixture.scope, '17'));
  }
  for (const price of ['-1','NaN','1.234','1000000']) assert.throws(() => p.preparePlan(fixture.source, fixture.scope, price));
});

test('one Save and one execution are followed by read-only recovery', async () => {
  const result = await runExecution();
  assert.equal(result.first.executed, true); assert.equal(result.second.readOnlyRecovery, true);
  assert.deepEqual(result.writes, ['/Product/SaveProductPriceSchedule','/Product/BatchProductPriceSchedule']);
});

test('uncertain writes, concurrent prices and unintended stock changes cannot trigger blind replay', async () => {
  const saved = await runExecution({ save_timeout: true });
  assert.equal(saved.first.error, 'TRANSPORT_OR_RESPONSE'); assert.equal(saved.second.error, 'RECONCILE_REQUIRED'); assert.equal(saved.writes.length, 1);
  assert.equal((await runExecution({ execute_timeout: true })).first.executed, true);
  assert.equal((await runExecution({ execute_before_timeout: true })).first.executed, false);
  assert.equal((await runExecution({ stock_side_effect: true })).first.verified, false);
  for (const options of [{ concurrent: true }, { duplicate: true }]) assert.equal((await runExecution(options)).writes.length, 0);
});

test('persisted timing rules cannot be silently accepted as default retail-price echoes', async () => {
  const service = new Service(); const directory = fs.mkdtempSync(path.join(os.tmpdir(), 'p9-price-fake-'));
  try {
    await p.executePlan(service, plan(), fixture.before, path.join(directory, 'journal.json'));
    const before = structuredClone(fixture.before), after = service.products;
    before[1].ProductTimingRuleList[0].uid = after[1].ProductTimingRuleList[0].uid = '123';
    assert.equal(p.verifyProducts(plan(), before, after).verified, false);
  } finally { fs.rmSync(directory, { recursive: true, force: true }); }
});

test('Python and retained Node price implementations agree on plans, wire fields and seven execution scenarios', async () => {
  const executions = {};
  for (const [name, options] of Object.entries({ normal: {}, save_timeout: { save_timeout: true }, execute_timeout: { execute_timeout: true },
    execute_before_timeout: { execute_before_timeout: true }, stock_side_effect: { stock_side_effect: true }, duplicate: { duplicate: true }, concurrent: { concurrent: true } }))
    executions[name] = await runExecution(options);
  const form = {};
  for (const [key, value] of new URLSearchParams(p.saveForm(plan()))) (form[key] ||= []).push(value);
  // JSON text whitespace is not a wire semantic difference.
  form.productDiscounts = JSON.parse(form.productDiscounts[0]);
  const python = spawnSync('python3', ['-B', path.join(__dirname, 'test_price_schedule.py'), '--parity-json'], { encoding: 'utf8' });
  assert.equal(python.status, 0, python.stderr);
  const result = JSON.parse(python.stdout); result.form.productDiscounts = JSON.parse(result.form.productDiscounts[0]);
  assert.deepEqual(result, { plan: plan(), form, executions });
});
