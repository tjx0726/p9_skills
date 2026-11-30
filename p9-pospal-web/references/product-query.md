# Read-only product information and store prices

Prefer [query_products.py](../scripts/query_products.py) for a repeatable lookup.
The retained [query-products.cjs](../scripts/query-products.cjs) reuses the existing
Node access/direct helpers and is useful for an authorized Node request context.
Read [Access and scope](access-and-scope.md) first. Both follow its bundled access
and API contracts; neither creates, edits, receives or transfers products.

## Prerequisites and inputs

- Python 3.10+ for the preferred script, or Node.js 24+ for the retained version,
  with HTTPS access to the authorized tenant. Each CLI uses its standard library;
  no Playwright package, browser or persisted cookies are needed.
- An existing authorized request context is preferred when available. Otherwise,
  use the selected owner's credential block. Independent employee login, WeChat and
  challenges still require the documented browser/sign-in route.
- Supply a trusted HTTPS origin, selected block and independently established
  expected store `userId`. Reuse the project's verified store mapping. If missing,
  establish the named store through the existing session/selector before querying;
  do not label a newly observed arbitrary ID as the intended store. A selector that
  returns one store is not proof that other stores or the organization are absent.
- Choose exactly one selector: `--keyword` (name/barcode search), `--barcode` (same
  search followed by an exact main/alternate barcode match), or repeatable
  `--product-id` (known record IDs, not business UIDs).
- Select one store per call. Compare stores by making separate scoped calls using
  their verified mappings. Keep those mappings and real product IDs outside the package.

## Run from an installed skill

Resolve the installed skill root rather than assuming this repository exists.
These shell examples assume that root is the working directory. Variables stand
for non-secret task inputs, not passwords; keep the project credential file external.

```bash
python3 -B scripts/query_products.py \
  --origin "$trustedOrigin" --store "$selectedBlock" \
  --expected-user-id "$expectedStoreId" --project-dir "$projectDir" \
  --keyword "$productName"

python3 -B scripts/query_products.py \
  --origin "$trustedOrigin" --store "$selectedBlock" \
  --expected-user-id "$expectedStoreId" --project-dir "$projectDir" \
  --barcode "$exactBarcode"

python3 -B scripts/query_products.py \
  --origin "$trustedOrigin" --store "$selectedBlock" \
  --expected-user-id "$expectedStoreId" --project-dir "$projectDir" \
  --product-id "$recordIdA" --product-id "$recordIdB"
```

Replace `python3 -B scripts/query_products.py` with `node scripts/query-products.cjs`
to run the retained Node implementation with the same flags and output schema.
Both accept English or Chinese search text without changing the workflow.

`--origin` and `--store` may instead use runtime `POSPAL_URL` / `POSPAL_STORE`.
`--credential-file` selects an already authorized private file, relative to
`--project-dir` or absolute. The access helper checks the declared runtime entries,
then authorized in-memory secure bindings, then the documented local fallback.
Neither CLI accepts a secret argument or connects to a secret manager itself.
Hosts can pass secure bindings to the access resolver in memory. Python hosts may
reuse an authorized `urllib` opener through `query_products(..., opener=authorized_opener)`;
omit `credentials` to retain its identity. A real supplied opener must include this
script's `NoRedirect` handler before any request. Arbitrary browser request contexts
are not a Python adapter. For an existing Node owner/staff context, use:

```javascript
const { queryProducts } = require(installedSkillRoot + '/scripts/query-products.cjs');
const result = await queryProducts({
  origin: trustedOrigin, expectedUserId: expectedStoreId,
  requestContext: authorizedContext.request, keyword: requestedName,
});
// Or use accessOptions with the selected block and host-supplied secure bindings.
```

The Node version composes `access.cjs`/`direct.cjs`; Python implements the same query
and credential-source contracts with `urllib`/`CookieJar` and its in-memory
`resolve_credentials(..., bindings=...)` interface. The retained Node helper also
supports the package's other domain methods; the Python script is product-query only.
Borrowed contexts/openers retain their identity and are not disposed. A standalone
session clears its memory cookies after the query. Missing/rejected access follows
the secure setup/reconnect procedure; do not repeat passwords through another tool.

## Search contract and verification

Keyword/barcode search defaults to enabled records (`--enable 1`). Use `--enable 0`
only when disabled records are requested; known-ID mode reads the specified record
regardless of its enabled flag. State the search scope when reporting an absence.

1. Confirm `/Setting/Info` against the expected store.
2. POST `/Product/LoadProductSummary` with `userId`, `keyword`, `enable`,
   `groupBySpu=false`, `categorysJson='[]'`, `productTagUidsJson='[]'` and empty
   `supplierUid`. Require a successful envelope and nonnegative `totalRecord`.
3. POST `/Product/LoadProductsByPage` with the same filters and `pageIndex` (from 1),
   `pageSize`, empty `orderColumn` and `asc=false`. Read record ID/UID from
   `contentView`'s `<tr data="ID" data-uid="UID">`, without evaluating scripts.
   Keep raw digit strings exact. Do not merge similarly named versions/specifications.
4. Check each page's expected row count and uniqueness. Recheck the store and
   summary count after paging. Changed totals, repeated pages, missing UIDs or a
   drifted response stop the query instead of declaring a product absent.
5. Independently read each candidate through `/Product/FindProduct`; require its
   record ID, store and page UID to match. Exact barcode mode compares the original
   main and alternate codes as text, including leading zeros. Server keyword hits
   alone are not an exact barcode match.

Default page size is 50; supported sizes are 10, 20, 50 and 100. Default maximum is
20 pages, configurable with `--max-pages` up to 100. Hitting that limit returns
`complete:false` and exit code 2; valid returned details do not prove full coverage.
There is no transactional snapshot: a stable count cannot rule out concurrent
same-count replacement. Resolve an observed identity conflict with fresh scoped reads.

## Output and failure behaviour

JSON output includes `verified`, `complete`, UTC `queriedAt`, search scope/count/pages
when applicable, and `products`. Each product has `id`, `uid`, `userId`, `name`,
`barcode`, `sellPrice`, `enable` and alternate `extBarcode` values. Missing fields
are `null`; zero remains zero. IDs are decimal strings in both query implementations.
Costs and unrelated detail metadata are not emitted.

For P9's current selling price use **`sellPrice`**. Do not substitute `RetailPrice`,
supplier RRP or `buyPrice`, even if those are populated or the current price is zero.
Currency and sale unit need the tenant/task context; the helper does not invent them.
Report separate same-name matches with identifying barcodes before choosing a version.
Native checkout promotions, member prices, client sync and physical scans remain
outside this product-record query's verification.

Exit 0 means the requested records/search completed; exit 1 means input, access,
identity, transport or schema failure; exit 2 means incomplete page coverage. Errors
emit an implementation-specific stable code and setup hint without raw responses or
exception details. For malformed CLI flags Python uses `ARGUMENTS`, while Node uses
its `ERR_PARSE_ARGS_*` code. A
transport failure is not automatically retried. Resolve its cause, confirm the same
identity and retry a failed read at most once under the parent skill's policy.

Run offline regression checks from an isolated copy of the skill folder with both
Python and Node installed. The shared synthetic fixture file drives both implementations;
the Node suite invokes the Python fixture runner and compares complete normalized
outputs for their common behaviour. No live account is used by these checks.

```bash
python3 -B -m unittest discover -s tests -p 'test_*.py' -v
node --test tests/*.test.cjs
python3 -B scripts/query_products.py --help
node scripts/query-products.cjs --help
```
