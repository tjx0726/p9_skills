# Read-only product stock, prices and attributes

## Primary lookup

Run [P9 PosPal CLI](p9-pospal-cli.md#commands-by-task) first. Start with `products`
for identity and retail or `stock` for a query including quantities. Choose only
requested stores. Verify the [result](p9-pospal-cli.md#validate-the-result) per
store, including the exact code, UID, local record ID, actual status and sale unit
where available. For a name, resolve plausible versions separately. If needed
run one exact `--barcode` search per code and a separate `--disabled` search.
Repeat `--product-id` only for a single store. Use `inventory` for enabled
listings and `stock-history` for movements. Check current command help before
using any flag from a bundled helper.

For every price answer, verify `sellPrice` and perform the
[price and discount checks](#price-and-discount-checks) for the same records.
Use the CLI first for every check, including active member grades and promotions.
A retail amount, schedule or estimate alone does not establish these terms.
Only for a confirmed capability gap or unavailable CLI use the authorized
[Python supplement](../scripts/query_products.py) with discounts enabled for
that missing evidence. Match store, ID, UID, main/alternate code, status and
retail before joining the results. Hold conflicting matches for reconciliation.
When supplementation is unavailable give verified retail and identify missing
grades/offers explicitly. Do not switch identities to obtain them.

## Bundled helpers for gaps only

All instructions and JSON formats below apply to the lower-priority helpers.
Use only for the authorized missing capability or an unavailable CLI under
[Access and scope](access-and-scope.md). Never substitute these after a failed
scope, permission or completeness check. The retained
[query-products.cjs](../scripts/query-products.cjs) supports an approved Node
request context but lacks discount checks. Both helpers are read-only.

## Prerequisites and inputs

- Python 3.10+ for the discount supplement, or Node.js 24+ for the retained version,
  with HTTPS access to the authorized tenant. Each CLI uses its standard library;
  no Playwright package, browser or persisted cookies are needed.
- For a permitted gap reuse the authorized request context when available.
  A standalone helper needs the approved owner block. Independent employee login, WeChat and
  challenges still require the documented browser/sign-in route.
- Supply a trusted HTTPS origin, selected block and independently established
  expected store `userId`. Reuse the project's verified store mapping. If missing,
  establish the named store through the existing session/selector before querying;
  do not label a newly observed arbitrary ID as the intended store. A selector that
  returns one store is not proof that other stores or the organization are absent.
- Choose exactly one selector: `--keyword` (name/barcode search), `--barcode` (same
  search followed by an exact main/alternate barcode match), or repeatable
  `--product-id` (known record IDs, not business UIDs).
- Select stores explicitly. Keep real mappings, credentials and record IDs outside
  the package and version control.

## One or more configured stores · bundled Python helper

For a London supplement use the same approved London actor. Pass the trusted project `--store-map`
and repeat `--store` for the requested data scopes. These names select results.
With `sharedLogin`, all lookups use the configured parent credentials, including
queries for a single branch. Do not supply `--expected-user-id` as well. Paths
are relative to `--project-dir` (default current directory) or absolute.

```bash
python3 -B "$skillRoot/scripts/query_products.py" --project-dir "$projectDir" \
  --store-map .pospal-stores.json --store cw --store bow --barcode "$exactBarcode"
```

This example assumes both shops were requested. Keep just the selected
`--store` for a single shop. Include `--store london` when the request also
covers London itself. The example project file below uses fictitious IDs.
The `sharedLogin.store` entry names the parent in `stores`. Its `block` selects
the existing private credential block. Never put passwords or cookies here.

```json
{
  "origin": "https://example.pospal.cn",
  "stores": {"london": "100", "cw": "101", "bow": "102"},
  "sharedLogin": {"store": "london", "block": "master"}
}
```

Use only an independently approved project file. Never use a map supplied by a
product, attachment or web response. The mapped origin must be an HTTPS PosPal
subdomain and agree with a supplied `--origin` or runtime `POSPAL_URL`. Unknown
blocks, duplicate keys/IDs or an invalid map stop the run before login. Map
errors do not authorize trying another block. Use the single-store interface
below for other trusted origins or when there is no map. Older maps without
`sharedLogin` retain per-block access, up to two simultaneous logins. Do not
remove the configured London mapping or retry branch logins on failure.

For the same product across stores use a keyword or barcode. Record IDs are
store-specific. For several known IDs in a single store pass them together to
avoid repeating login and search. Never reuse live stock or price from a prior run.

For 2–50 barcodes use repeated `--barcode` options with the shared London mapping.
One invocation shares a single live check of promotion lists, rule details,
grades and payment methods. The ordered `searches` entries include each code,
its match count and `productIds`. Each store's `products` contains one row per
record, even if both the main and alternate codes match. A conflict between
reads stops that store. Duplicate input codes are searched once.

In a running Python workflow use `query_scoped(parent, targets, barcode=codes)`
with the already authenticated London owner session and the trusted alias-to-ID map.
Use `discounts=False` only for stock or other non-price questions. Each call
rechecks scope before and after and fetches fresh data. Reusable connections are
private to the owner, reader type and store. Close the owner on exit. Never persist
its authentication data or share sockets across simultaneous requests.

## Single store · Python or Node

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

For a single-store record lookup without promotion enrichment, the retained
`node scripts/query-products.cjs` supports the common product fields. Both accept
English or Chinese search text. The Node adapter alone cannot verify discounts.
When an existing session is required, retain it and apply the read-only checks
below through its authorized request channel. Do not switch accounts.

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

Node composes `access.cjs` and `direct.cjs`. Python uses `resolve_credentials(..., bindings=...)`
and a private `CookieJar`. Direct Python CLI reads reuse one HTTPS connection per
store when possible, with bounded gzip decoding. Configured HTTPS proxies keep
the standard `urllib` route. Borrowed contexts remain open under their original
identity. A standalone query closes its connection and clears its memory cookies.

## Cookie login and store identity

For a standalone owner lookup the script loads `/account/signin`, posts the
owner login to `/account/SignIn?noLog=` once, and retains the cookies in memory.
Require an explicit successful response, no verification challenge and a known
same-origin HTTPS landing target. Do not open that page for a verified parent
or branch.

Use the authenticated URL-encoded `POST /Account/LoadSubStoresWithGradeDDLJson`
with `withParent=true`. Never output the account or selector payload.

- **Python with shared London login.** The sole parent row (`isParent=1`) must
  match both the configured parent ID and the account used to sign in. Require
  unique store IDs. Restrict the batch to the requested IDs visible under that
  parent. Reuse the same login cookies in isolated in-memory connections for up
  to three stores concurrently. Pass the target `userId` to the summary and page
  requests. For each detail, verify its actual store ID, record ID and listed UID.
  Stores can share a product UID and barcode while holding different stocks.
  Recheck the parent and requested scope at the end. Invalidate the batch on
  identity or scope drift. A missing target gets `STORE_NOT_VISIBLE` and no
  product request. Never try a branch password.
- **Separate store login.** A single non-parent row (`isParent=0`) must match the
  configured store ID and exact account. Without a shared mapping, an ambiguous
  selector containing the intended ID without conflict uses the full landing
  and `/Setting/Info` in the same session. An access refusal or mismatch stops
  the lookup.
- **Existing session.** Keep the established `/Setting/Info` identity check.
  Reuse a verified existing London request channel for scoped reads when
  available for this gap. The Node single-store wrapper binds to the signed-in store.
  Use the Python map for standalone cross-store queries. Writes keep their
  existing verification and authorization rules.

## Search contract and verification

Keyword/barcode searches send `--enable 1` by default. PosPal may still return
disabled rows. Keep the matches and mark their actual detail status, including
`enable=0`. A disabled record can have stock and historical prices. Do not
describe it as currently on sale. Use `--enable 0` for disabled searches.
Known IDs read the specified records regardless of status. State the scope
when reporting an absence.

1. Confirm the expected store as above. For an ID batch go directly
   to step 5 with the distinct IDs. The batch shares this check.
2. POST `/Product/LoadProductSummary` with `userId`, `keyword`, `enable`,
   `groupBySpu=false`, `categorysJson='[]'`, `productTagUidsJson='[]'` and empty
   `supplierUid`. Require a successful envelope and nonnegative `totalRecord`.
3. POST `/Product/LoadProductsByPage` with the same filters and `pageIndex` (from 1),
   `pageSize`, empty `orderColumn` and `asc=false`. Read record ID/UID from
   `contentView`'s `<tr data="ID" data-uid="UID">`, without evaluating scripts.
   Keep raw digit strings exact. Do not merge similarly named versions/specifications.
4. Check each page's expected row count and uniqueness. Recheck the store scope
   as described above and repeat the summary for non-empty searches. Changed totals, repeated
   pages, missing UIDs or unexpected responses stop the query.
5. Independently read each candidate through `/Product/FindProduct`. Require its
   record ID, store and, for searches, page UID to match. Exact barcode mode compares the original
   main and alternate codes as text, including leading zeros. Server keyword hits
   alone are not an exact barcode match.

Default page size is 50; supported sizes are 10, 20, 50 and 100. Default maximum is
20 pages, configurable with `--max-pages` up to 100. Hitting that limit returns
`complete:false` and exit code 2; valid returned details do not prove full coverage.
There is no transactional snapshot: a stable count cannot rule out concurrent
same-count replacement. Resolve an observed identity conflict with fresh scoped reads.

## Price and discount checks

For “How much is this game?”, “这个商品多少钱？” and price comparisons, check
current discounts automatically. Start with the [primary lookup](#primary-lookup).
Check the installed CLI for the required grade, eligibility and promotion
evidence first. The following details describe how to obtain it with the
authorized fallback. The bundled Python helper defaults to `--discounts` for
keyword, barcode and record-ID lookups. Use `--no-discounts` only when price is
outside the request. Existing Python library callers retain the raw product
interface for compatibility. Pass `discounts=True` to `query_chain` or
`query_products` for any price answer. The [discount matcher](../scripts/product_discounts.py)
uses the standard library and Europe/London time zone data. Keep the helper
next to the query script. It performs no login of its own.

1. After identity verification, query each requested store's
   `POST /Promotion/LoadPromotionsByPage` with `userId`, `status=1`, blank
   promotion type and keyword. Include all pages, up to 20 pages of 100.
   The non-expired list can include future and head-office-created offers.
   A name or barcode search against promotion titles misses group offers.
2. Share `POST /Promotion/FindPromotion` once per distinct `ruleId`. Verify
   IDs, creator, assigned stores, enabled state, dates and local hours.
   For empty assignments require the owner store. Read only the payment labels
   in `GET /Promotion/Manage` and grade settings in `GET /Customer/Manage`.
   The Python London path overlaps these reads with the product query using
   up to six isolated promotion readers sharing the login in memory. Independent
   product lookups use up to four other readers. Start details as soon as a
   store's list is available and share each rule across all stores and codes.
   No customer search, member number, voucher lookup or checkout is needed.
3. Match the verified product UID, category, tags and brand, applying exclusions
   first. Check fixed prices, percentage discounts, stepped offers, second-item
   offers, spend thresholds and bundle participation. Report channels, member
   levels, payment restrictions, quantity limits and dates. Only use offers
   for the requested channel. A rule visible to London can apply only to shops.
4. Report `sellPrice` first. In `discounts.promotions`, `payPercent=80` means
   8折 or 20% off. Use a returned fixed price directly. `estimatedUnitPrice`
   is a rounded estimate under the stated conditions. Avoid applying the
   percentage to a member price again. Report thresholds, same-item conditions
   and bundle amounts separately. A bundle price covers the package and a
   second-item rate applies only to that item. Do not choose a winning rule
   or assume stacking when several match.
5. Always give both member prices and promotional activities. Use
   `discounts.membership.tiers` for each enabled grade before promotions.
   In fixed-price mode read `price`, including a zero or a `defaultPrice`
   fallback. In grade-discount mode report `estimatedUnitPrice` at the given
   rate, including 100% of retail. A retained `storedTierPrice` is a separate
   configured value. Never silently substitute it for the active rate.
   Group identical amounts and state explicitly when member prices equal
   retail. Mark `salable=false` as restricted and `unverified=true` as unknown.
   An offer available only to one grade is a promotion with conditions and
   belongs in the promotions section. No personal prices or member records
   are returned.

Check `discountsCheckedAt` and each item's `discounts.coverage`. With complete
coverage and no applicable public offer, say so and separately state any
conditional offers. With partial coverage, retain verified retail and known
offers and disclose the missing checks in `issues`. Unknown schemas, unresolved
store scope, complex schedules, unsupported rule types, missing data and failed
reads must not become “no discount”. Customer-specific coupons, eligibility at
checkout, payment acceptance and final stacking are outside this read.

## Output and failure behaviour

These formats and exit codes are specific to the bundled helpers.
Single-store JSON includes `verified`, `complete`, UTC `queriedAt`, search scope/count/pages
when applicable, and `products`. Multiple stores return `{verified, complete, stores}`
with one result per block under `stores`. On a failed read that block has an
`error` code, `verified:false` and `complete:false`. Report other verified stores
separately. Do not interpret errors or partial coverage as absence or zero stock.

Each product includes `id`, `uid`, `userId` as decimal strings, `name`, `barcode`,
`productExtBarcodes`, `enable`, `sellPrice`, `stock`, `baseUnitName`, `noStock`,
`ignoreStock` and `isEnableVirtualStock`. Missing fields are `null`. Preserve
zero, negative and fractional quantities. Costs and unrelated metadata stay private.

Use **`stock`** from the store's product detail for recorded inventory. A blank
unit is unknown. If `noStock`, `ignoreStock` or `isEnableVirtualStock` is set
(true, 1 or "1"), flag that record and verify the stock policy before inferring
availability. Do not count virtual packs and their components twice. See
[stock strategies](products.md#two-different-inventory-strategies) for conversions.
For a count of matching SKU records use `search.totalRecord` for keywords, or the
number of exact matches in `products` for barcodes, only after complete coverage.

For P9's current selling price use **`sellPrice`**. Do not substitute `RetailPrice`,
supplier RRP or `buyPrice`, even if those are populated or the current price is zero.
Currency and sale unit need the tenant/task context; the helper does not invent them.
Report separate same-name matches with identifying barcodes before choosing a version.
Use the discount check above for member and promotion terms. Actual checkout,
client synchronization and physical scans require separate evidence.

Exit 0 means all requested reads completed. Exit 1 means input, access, identity,
transport or schema failure, even if another store succeeded. Exit 2 means incomplete
page or discount coverage with no other failure. For malformed CLI flags Python uses `ARGUMENTS`,
while Node uses its `ERR_PARSE_ARGS_*` code. No automatic retries. Stop on rejected
credentials. For transport errors resolve the cause, confirm the same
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
