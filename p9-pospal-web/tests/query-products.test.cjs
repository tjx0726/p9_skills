'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const { spawnSync } = require('node:child_process');
const path = require('node:path');
const fs = require('node:fs');
const { queryProducts, createReadOnlyRequestFactory } = require('../scripts/query-products.cjs');
const f = require('./fixtures.cjs');

test('product queries preserve exact identifiers and current zero prices, excluding costs/private fields', async () => {
  const service = f.service({ productFields: { name: '测试 Box', sellPrice: 0, RetailPrice: 99,
    buyPrice: 17, enable: 1, privateNote: 'not requested' } });
  const result = await queryProducts({ origin: f.ORIGIN, expectedUserId: '100', productIds: ['321', '321'],
    requestContext: service.context(true) });
  assert.equal(result.verified, true);
  assert.deepEqual(result.products, [{ id: '321', uid: '9223372036854775805', userId: '100',
    name: '测试 Box', barcode: 'TEST-PRODUCT', sellPrice: 0, enable: 1, productExtBarcodes: null,
    stock: null, baseUnitName: null, noStock: null, ignoreStock: null, isEnableVirtualStock: null }]);
  assert.equal(service.calls.filter(c => c.path === '/Setting/Info').length, 1);
  assert.equal(service.calls.filter(c => c.path === '/Product/FindProduct').length, 1);
  assert.equal(service.calls.some(c => /Save|Update|Delete/.test(c.path)), false);
  assert.equal(service.disposals, 0);
});

function searchOptions(products, overrides = {}) {
  const service = f.service({ products, ...overrides });
  return { service, input: { origin: f.ORIGIN, expectedUserId: '100', keyword: '测试 Box', pageSize: 10,
    requestContext: service.context(true) } };
}
const sampleProducts = () => Array.from({ length: 11 }, (_, i) => ({ id: String(321 + i),
  uid: (9223372036854775000n + BigInt(i)).toString(), userId: 100, name: '测试 Box',
  barcode: '000' + i, productExtBarcodes: i === 7 ? [{ extBarcode: '000-ALIAS' }] : [], sellPrice: i, enable: 1 }));

test('name search covers all pages and retains separate same-name SKUs and exact 64-bit UIDs', async () => {
  const { service, input } = searchOptions(sampleProducts());
  const result = await queryProducts(input);
  assert.equal(result.complete, true);
  assert.equal(result.products.length, 11);
  assert.equal(result.products[10].uid, '9223372036854775010');
  assert.equal(result.products[0].barcode, '0000');
  assert.equal(service.calls.filter(c => c.path === '/Product/LoadProductsByPage').length, 2);
  assert.equal(service.calls.filter(c => c.path === '/Product/FindProduct').length, 11);
  assert.equal(service.calls.filter(c => c.path === '/Setting/Info').length, 2);
  assert.equal(service.calls.filter(c => c.path === '/Product/LoadProductSummary').length, 2);
  assert.equal(service.writes, 0);
});

test('barcode mode matches exact main/alternate barcodes and preserves leading zeros', async () => {
  const { input } = searchOptions(sampleProducts());
  delete input.keyword;
  const result = await queryProducts({ ...input, barcode: '000-ALIAS' });
  assert.equal(result.products.length, 1);
  assert.equal(result.products[0].barcode, '0007');
  assert.deepEqual(result.products[0].productExtBarcodes, [{ extBarcode: '000-ALIAS' }]);
  const empty = await queryProducts({ ...input, barcode: '7' });
  assert.equal(empty.complete, true);
  assert.deepEqual(empty.products, []);
});

test('page limits produce explicit partial coverage; empty, changed and malformed searches cannot fake absence', async () => {
  const { input } = searchOptions(sampleProducts());
  const partial = await queryProducts({ ...input, maxPages: 1 });
  assert.equal(partial.complete, false);
  assert.equal(partial.products.length, 10);
  assert.equal(partial.search.totalRecord, 11);
  const empty = searchOptions([]);
  assert.deepEqual((await queryProducts(empty.input)).products, []);
  assert.equal(empty.service.calls.some(c => c.path === '/Product/FindProduct'), false);
  for (const overrides of [{ repeatPage: true }, { missingRowUid: true }, { summaryChange: true },
    { productFields: { uid: '111' } }, { productFields: { userId: 200 } }, { productFields: { productExtBarcodes: {} } }]) {
    const run = searchOptions(sampleProducts(), overrides);
    await assert.rejects(queryProducts(run.input));
    assert.equal(run.service.writes, 0);
  }
});

test('invalid selectors stop before authentication or a business request', async () => {
  let opened = 0;
  const options = { origin: f.ORIGIN, expectedUserId: '100', requestFactory: { newContext: async () => { opened++; } } };
  for (const input of [{}, { keyword: '' }, { productIds: ['invalid'] }, { productIds: ['321'], keyword: 'name' },
    { keyword: 'name', pageSize: 999 }, { keyword: 'name', maxPages: 0 }])
    await assert.rejects(queryProducts({ ...options, ...input }));
  assert.equal(opened, 0);
});

test('a missing selling price is null; RetailPrice and buyPrice never fill it', async () => {
  const service = f.service({ productFields: { RetailPrice: 99, buyPrice: 17 } });
  const result = await queryProducts({ origin: f.ORIGIN, expectedUserId: '100', productIds: ['321'],
    requestContext: service.context(true) });
  assert.equal(result.products[0].sellPrice, null);
});

test('native memory transport completes owner login redirects and enforces a read-only route allowlist', async () => {
  const calls = [];
  let isParent = 1;
  const fetchImpl = async (url, input) => {
    const path = url.pathname;
    calls.push({ path, ...input });
    assert.equal(input.redirect, 'manual');
    if (path === '/account/signin') return new Response('<html>Sign in</html>', {
      headers: { 'Set-Cookie': 'session=FAKE-COOKIE; Path=/; Secure; HttpOnly' } });
    assert.equal(input.headers.get('Cookie'), path === '/account/SignIn' ? 'session=FAKE-COOKIE' :
      'session=FAKE-COOKIE; auth=FAKE-AUTH');
    if (path === '/account/SignIn') {
      assert.equal(new URLSearchParams(input.body).get('userName'), 'FAKE-OWNER');
      return Response.json({ successed: true, msg: '/Home' }, {
        headers: { 'Set-Cookie': 'auth=FAKE-AUTH; Path=/; Secure; HttpOnly' } });
    }
    if (path === '/Account/LoadSubStoresWithGradeDDLJson')
      return Response.json({ successed: true, stores: [{ id: 100, account: 'FAKE-OWNER', isParent }] });
    if (path === '/Home') return new Response(null, { status: 302, headers: { Location: '/Dashboard' } });
    if (path === '/Dashboard') return new Response(null, { status: 302, headers: { Location: '/Dashboard/Retail' } });
    if (path === '/Dashboard/Retail') return new Response('<html>Dashboard</html>');
    if (path === '/Setting/Info') return new Response('<script>var userId = "100";</script>');
    if (path === '/Product/FindProduct') return new Response(f.rawJson({ successed: true,
      product: { id: 321, uid: '9223372036854775805', userId: 100, sellPrice: 12 } }));
    throw new Error('No synthetic route');
  };
  const requestFactory = createReadOnlyRequestFactory({ fetchImpl });
  const options = { origin: f.ORIGIN, expectedUserId: '100', productIds: ['321'], requestFactory,
    accessOptions: { block: 'shop', mode: 'owner', runtime: {}, localTexts: [
      'pospal_shop_username=FAKE-OWNER\npospal_shop_password=FAKE-PASSWORD'] } };
  const result = await queryProducts(options);
  assert.equal(result.products[0].sellPrice, 12);
  assert.equal(calls.filter(c => c.path === '/account/SignIn').length, 1);
  assert.ok(calls.some(c => c.path === '/Setting/Info'));
  calls.length = 0;
  isParent = 0;
  assert.equal((await queryProducts(options)).products[0].sellPrice, 12);
  assert.deepEqual(calls.map(c => c.path), ['/account/signin', '/account/SignIn',
    '/Account/LoadSubStoresWithGradeDDLJson', '/Product/FindProduct']);
  assert.match(calls.at(-1).headers.get('Cookie'), /auth=FAKE-AUTH/);
  const context = await requestFactory.newContext({ baseURL: f.ORIGIN, ignoreHTTPSErrors: false });
  const before = calls.length;
  for (const url of [f.ORIGIN + '/Product/SaveProduct', 'https://foreign.example.test/Setting/Info',
    f.ORIGIN + '/Product/FindProduct#fragment']) {
    await assert.rejects(context.fetch(url, { method: 'POST', headers: {}, maxRedirects: 0, maxRetries: 0 }), { code: 'READ_ONLY_ROUTE' });
  }
  assert.equal(calls.length, before);
  await context.dispose();
});

test('cookie paths, expiry, rejected domains and disposal do not leak session state', async () => {
  const seen = [];
  let counter = 0;
  const factory = createReadOnlyRequestFactory({ now: () => 10000, fetchImpl: async (_url, input) => {
    seen.push(input.headers.get('Cookie'));
    const headers = new Headers();
    if (!counter++) {
      for (const cookie of ['root=R; Path=/', 'product=P; Path=/Product',
        'expired=E; Path=/; Max-Age=0', 'foreign=F; Domain=foreign.example.test; Path=/'])
        headers.append('Set-Cookie', cookie);
    }
    return new Response('{}', { headers });
  } });
  const context = await factory.newContext({ baseURL: f.ORIGIN, ignoreHTTPSErrors: false });
  const read = async path => {
    const response = await context.fetch(f.ORIGIN + path, { method: path.startsWith('/Product/') ? 'POST' : 'GET',
      headers: {}, maxRedirects: 0, maxRetries: 0, timeout: 1000 });
    await response.dispose();
  };
  await read('/account/signin');
  await read('/Setting/Info');
  await read('/Product/FindProduct');
  await context.dispose();
  await read('/Setting/Info');
  assert.deepEqual(seen, [null, 'root=R', 'product=P; root=R', null]);
});

test('transport failure is attempted once and oversized streaming bodies are rejected', async () => {
  let calls = 0;
  const factory = createReadOnlyRequestFactory({ fetchImpl: async () => { calls++; throw new Error('FAKE-PRIVATE-DETAIL'); } });
  const input = { method: 'GET', headers: {}, maxRedirects: 0, maxRetries: 0, timeout: 1000 };
  const context = await factory.newContext({ baseURL: f.ORIGIN, ignoreHTTPSErrors: false });
  await assert.rejects(context.fetch(f.ORIGIN + '/Setting/Info', input), error =>
    error.code === 'TRANSPORT_OR_RESPONSE' && !error.message.includes('FAKE-PRIVATE-DETAIL'));
  assert.equal(calls, 1);
  const large = await createReadOnlyRequestFactory({ fetchImpl: async () => new Response('x'.repeat(8 * 1024 * 1024 + 1)) })
    .newContext({ baseURL: f.ORIGIN, ignoreHTTPSErrors: false });
  const response = await large.fetch(f.ORIGIN + '/Setting/Info', input);
  await assert.rejects(response.body(), { code: 'RESPONSE_TOO_LARGE' });
  await context.dispose(); await large.dispose();
});

test('owned contexts are disposed after detail failure without a second login or business write', async () => {
  const service = f.service({ wrongProductId: true });
  await assert.rejects(queryProducts({ origin: f.ORIGIN, expectedUserId: '100', productIds: ['321'],
    requestFactory: service.requestFactory, accessOptions: { block: 'account1', mode: 'owner', runtime: {},
      localTexts: ['account1=FAKE-OWNER\naccount1_password=FAKE-PASSWORD'] } }), { code: 'PRODUCT_ID_MISMATCH' });
  assert.equal(service.disposals, 1);
  assert.equal(service.calls.filter(c => c.path === '/account/SignIn').length, 1);
  assert.equal(service.writes, 0);
});

test('CLI help is self-contained and invalid arguments expose no argument values', () => {
  const cli = path.join(__dirname, '../scripts/query-products.cjs');
  const help = spawnSync(process.execPath, [cli, '--help'], { encoding: 'utf8', env: {} });
  assert.equal(help.status, 0);
  assert.match(help.stdout, /--barcode/);
  assert.match(help.stdout, /p9-pospal first/);
  assert.match(help.stdout, /update check or upgrade fails/);
  const invalid = spawnSync(process.execPath, [cli, '--password=FAKE-PRIVATE-INPUT'], { encoding: 'utf8', env: {} });
  assert.equal(invalid.status, 1);
  assert.doesNotMatch(invalid.stdout + invalid.stderr, /FAKE-PRIVATE-INPUT/);
  assert.match(JSON.parse(invalid.stderr).error, /^ERR_PARSE_ARGS/);
  const missing = spawnSync(process.execPath, [cli], { encoding: 'utf8', env: {} });
  assert.equal(JSON.parse(missing.stderr).error, 'QUERY_SETUP_REQUIRED');
});

test('Python and retained Node implementations agree on shared product fixtures', async () => {
  const fixtures = JSON.parse(fs.readFileSync(path.join(__dirname, 'product-query-fixtures.json'), 'utf8'));
  const actual = [];
  for (const scenario of fixtures.cases) {
    const service = f.service({ products: fixtures.products, landingRedirect: '/Dashboard', ...scenario.options });
    let result;
    try {
      result = await queryProducts({ origin: f.ORIGIN, expectedUserId: '100', ...scenario.input,
        requestFactory: service.requestFactory, accessOptions: { block: 'account1', mode: 'owner', runtime: {},
          localTexts: ['account1=FAKE-OWNER\naccount1_password=FAKE-PASSWORD'] } });
      delete result.queriedAt;
      assert.deepEqual(result.products.map(p => p.id), scenario.expectedIds);
      assert.equal(result.complete, scenario.complete);
    } catch (error) {
      assert.equal(error.code, scenario.error);
      result = { error: error.code };
    }
    assert.equal(service.writes, 0);
    assert(service.calls.length > 0);
    if (scenario.options?.selector) {
      const paths = service.calls.map(c => c.path);
      assert.equal(paths.filter(p => p === '/account/SignIn').length, 1);
      if (scenario.options.selector.length <= 1) {
        assert.equal(paths.some(p => ['/Home', '/Dashboard', '/Dashboard/Retail', '/Setting/Info'].includes(p)), false);
      }
      if (scenario.error) assert.equal(paths.includes('/Product/FindProduct'), false);
    }
    actual.push({ name: scenario.name, result });
  }
  const python = spawnSync('python3', ['-B', path.join(__dirname, 'test_product_query.py'), '--parity-json'], { encoding: 'utf8' });
  assert.equal(python.status, 0, python.stderr);
  assert.deepEqual(JSON.parse(python.stdout), actual);
});
