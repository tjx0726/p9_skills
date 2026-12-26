'use strict';

const { queryProductDetails } = require('./direct.cjs');
const { idString } = require('./games.cjs');
const { parseArgs } = require('node:util');
const path = require('node:path');

function failure(code) {
  const error = new Error(`PosPal ${code}; no automatic retry.`);
  error.code = code;
  return error;
}

// A narrowly scoped, in-memory request transport. No browser/package install,
// cookie export, password logging, automatic redirect or automatic retry.
function createReadOnlyRequestFactory({ fetchImpl = globalThis.fetch, now = Date.now } = {}) {
  return { supportsBranchLookup: true, newContext: async ({ baseURL, ignoreHTTPSErrors }) => {
    const origin = new URL(baseURL);
    if (origin.protocol !== 'https:' || origin.origin !== baseURL || ignoreHTTPSErrors !== false)
      throw failure('ORIGIN');
    const cookies = new Map();
    const routes = {
      GET: new Set(['/account/signin', '/Home', '/Dashboard', '/Dashboard/Retail', '/Setting/Info']),
      POST: new Set(['/account/SignIn', '/Account/LoadSubStoresWithGradeDDLJson',
        '/Product/FindProduct', '/Product/LoadProductSummary', '/Product/LoadProductsByPage']),
    };
    function remember(header, url) {
      const [pair, ...attributes] = header.split(';');
      const index = pair.indexOf('=');
      if (index < 1) return;
      const name = pair.slice(0, index).trim(), value = pair.slice(index + 1).trim();
      let path = url.pathname.slice(0, url.pathname.lastIndexOf('/')) || '/';
      let expires = Infinity, maxAge;
      for (const attribute of attributes) {
        const split = attribute.indexOf('='), key = (split < 0 ? attribute : attribute.slice(0, split)).trim().toLowerCase();
        const val = split < 0 ? '' : attribute.slice(split + 1).trim();
        if (key === 'domain') {
          const domain = val.toLowerCase().replace(/^\./, '');
          if (!domain || (url.hostname !== domain && !url.hostname.endsWith('.' + domain))) return;
        }
        if (key === 'path' && val.startsWith('/')) path = val;
        if (key === 'expires' && Number.isFinite(Date.parse(val))) expires = Date.parse(val);
        if (key === 'max-age' && /^-?\d+$/.test(val)) maxAge = Number(val);
      }
      if (maxAge !== undefined) expires = now() + maxAge * 1000;
      const key = name + '\0' + path;
      if (expires <= now()) cookies.delete(key);
      else cookies.set(key, { name, value, path, expires });
    }
    return {
      dispose: async () => { cookies.clear(); },
      fetch: async (urlText, input) => {
        const url = new URL(urlText);
        if (url.origin !== origin.origin || url.username || url.password || url.hash ||
            input.maxRedirects !== 0 || input.maxRetries !== 0 || !routes[input.method]?.has(url.pathname))
          throw failure('READ_ONLY_ROUTE');
        const headers = new Headers(input.headers);
        const applicable = [...cookies.values()].filter(cookie => cookie.expires > now() &&
          (url.pathname === cookie.path || url.pathname.startsWith(cookie.path.endsWith('/') ? cookie.path : cookie.path + '/')));
        applicable.sort((a, b) => b.path.length - a.path.length);
        if (applicable.length) headers.set('Cookie', applicable.map(cookie => `${cookie.name}=${cookie.value}`).join('; '));
        let response;
        try {
          response = await fetchImpl(url, { method: input.method, headers, body: input.data,
            redirect: 'manual', signal: AbortSignal.timeout(input.timeout) });
        } catch { throw failure('TRANSPORT_OR_RESPONSE'); }
        for (const header of response.headers.getSetCookie()) remember(header, url);
        return {
          url: () => response.url || url.href,
          status: () => response.status,
          headers: () => Object.fromEntries(response.headers),
          body: async () => {
            const reader = response.body?.getReader();
            if (!reader) return Buffer.alloc(0);
            const chunks = [];
            let size = 0;
            while (true) {
              const { value, done } = await reader.read();
              if (done) return Buffer.concat(chunks);
              size += value.byteLength;
              if (size > 8 * 1024 * 1024) { await reader.cancel(); throw failure('RESPONSE_TOO_LARGE'); }
              chunks.push(Buffer.from(value));
            }
          },
          dispose: async () => { if (response.body && !response.bodyUsed) await response.body.cancel(); },
        };
      },
    };
  } };
}

async function queryProducts({ productIds = [], keyword, barcode, enable = '1', pageSize = 50, maxPages = 20, ...options }) {
  if (!Array.isArray(productIds) || [productIds.length > 0, keyword !== undefined, barcode !== undefined].filter(Boolean).length !== 1 ||
      (keyword !== undefined && (typeof keyword !== 'string' || !keyword.trim())) ||
      (barcode !== undefined && (typeof barcode !== 'string' || !barcode.trim()))) throw failure('PRODUCT_INPUT');
  const ids = [...new Set(productIds.map(idString))];
  if (!['0', '1'].includes(enable) || ![10, 20, 50, 100].includes(pageSize) ||
      !Number.isInteger(maxPages) || maxPages < 1 || maxPages > 100) throw failure('PRODUCT_SEARCH_INPUT');
  const products = [];
  const search = await queryProductDetails(
    { ...options, requestFactory: options.requestFactory || createReadOnlyRequestFactory() },
    { ids, keyword: keyword ?? barcode, enable, pageSize, maxPages },
    product => {
      if (product.productExtBarcodes != null && (!Array.isArray(product.productExtBarcodes) ||
          product.productExtBarcodes.some(item => !item || typeof item.extBarcode !== 'string'))) throw failure('PRODUCT_BARCODE_CONTRACT');
      if (barcode !== undefined && product.barcode !== barcode.trim() &&
          !(product.productExtBarcodes || []).some(item => item.extBarcode === barcode.trim())) return;
      const row = {};
      for (const key of ['id', 'uid', 'userId']) row[key] = product[key] == null ? null : idString(product[key]);
      for (const key of ['name', 'barcode', 'sellPrice', 'enable', 'stock', 'baseUnitName',
        'noStock', 'ignoreStock', 'isEnableVirtualStock']) row[key] = product[key] ?? null;
      row.productExtBarcodes = product.productExtBarcodes?.map(item => ({ extBarcode: item.extBarcode })) ?? null;
      products.push(row);
    });
  return { verified: true, complete: search.complete, queriedAt: new Date().toISOString(),
    ...(ids.length ? {} : { search: { keyword: keyword ?? barcode, enable, totalRecord: search.totalRecord, pages: search.pages } }), products };
}

const HELP = `Use p9-pospal first for every operation. Check capabilities when current.
If the update check or upgrade fails, continue with an authorized fallback.
This Node.js 24+ helper is for authorized fallback use only.
Never use it to retry denied access. See references/product-query.md.
Usage: node scripts/query-products.cjs --origin HTTPS_ORIGIN --store BLOCK
  --expected-user-id STORE_ID [--project-dir PROJECT] [--credential-file FILE]
  (--keyword TEXT | --barcode TEXT | --product-id ID [--product-id ID ...])
  [--enable 1|0] [--page-size 10|20|50|100] [--max-pages 1..100]
Credentials come from the approved runtime/binding/local source, never arguments.
JSON includes sellPrice, stock, baseUnitName and stock flags. Null means missing. Exit 2 means incomplete pages.
For promotions and member terms, the authorized fallback is query_products.py.
`;

async function main(args = process.argv.slice(2)) {
  const { values } = parseArgs({ args, options: {
    help: { type: 'boolean' }, origin: { type: 'string' }, store: { type: 'string' },
    'expected-user-id': { type: 'string' }, 'project-dir': { type: 'string' }, 'credential-file': { type: 'string' },
    'product-id': { type: 'string', multiple: true }, keyword: { type: 'string' }, barcode: { type: 'string' },
    enable: { type: 'string', default: '1' }, 'page-size': { type: 'string', default: '50' },
    'max-pages': { type: 'string', default: '20' },
  } });
  if (values.help) { process.stdout.write(HELP); return; }
  const origin = values.origin || process.env.POSPAL_URL;
  const block = values.store || process.env.POSPAL_STORE;
  if (!origin || !block || !values['expected-user-id']) throw failure('QUERY_SETUP_REQUIRED');
  const result = await queryProducts({ origin, expectedUserId: values['expected-user-id'],
    productIds: values['product-id'], keyword: values.keyword, barcode: values.barcode,
    enable: values.enable, pageSize: Number(values['page-size']), maxPages: Number(values['max-pages']),
    accessOptions: { block, projectDir: path.resolve(values['project-dir'] || process.cwd()),
      ...(values['credential-file'] ? { credentialFile: values['credential-file'] } : {}) } });
  process.stdout.write(JSON.stringify(result, null, 2) + '\n');
  if (!result.complete) process.exitCode = 2;
}

if (require.main === module) main().catch(error => {
  const code = typeof error.code === 'string' && /^[A-Z][A-Z0-9_]*$/.test(error.code) ? error.code : 'QUERY_FAILED';
  process.stderr.write(JSON.stringify({ error: code, hint: 'Check the skill setup and query reference; do not retry rejected credentials.' }) + '\n');
  process.exitCode = 1;
});

module.exports = { createReadOnlyRequestFactory, queryProducts, main };
