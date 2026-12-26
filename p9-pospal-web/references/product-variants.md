# Existing-group variants and their prices

Use this branch to add separately stocked, ordinary specifications to **one existing
multi-spec group** in explicitly selected stores. It packages the zero-stock
creation and exact-new-product copy contract observed on 2026-11-30. Use
[Products](products.md) for identity selection and [Access and scope](access-and-scope.md)
for the approved session. Installing or testing these scripts performs no business action.

## Choose the operation

Use [P9 PosPal CLI](p9-pospal-cli.md) first for each operation. Check current
support for store visibility, full groups, barcode conflicts (enabled and
disabled), creation, copy and price changes. Retain every protection check
and recheck new codes, prices and stock through the CLI first in each approved
store. A [price preview](p9-pospal-cli.md#price-previews) and a separately
authorized execution are distinct steps. The helpers below are only for an
authorized capability gap or unavailable CLI.

| Required result | Fallback implementation |
| --- | --- |
| Add variants and set their initial retail and explicitly selected member-category prices | Python [product_variants.py](../scripts/product_variants.py), retained Node [product-variants.cjs](../scripts/product-variants.cjs). |
| Change existing products' retail and selected existing member tiers to one amount | Existing Python [price_schedule.py](../scripts/price_schedule.py) and Node [price-schedule.cjs](../scripts/price-schedule.cjs); follow [Price schedule](price-schedule.md). They create and verify an immediate adjustment document. |
| Align each product's Normal price with its own retail, including missing Normal rows | [Normal price audit](normal-price-audit.md). |

Choose **one implementation per operation**, retaining its private job and journal.
Creation prices and a later price adjustment are separate actions. Read fresh
created IDs/UIDs and price form rows before preparing a later adjustment. Do not
repeat creation to change a price or execute both languages against the same job.

The fixed-amount price helper preserves wholesale, cost, stock, individual overrides
and unselected member tiers. Its documented limits still apply: selected tiers must
already exist, and differing per-store baselines need separate scoped documents.
A supplier RRP must be verified for the exact product, sale unit and currency before
using it as the requested amount; RRP is not a purchase cost.

## Creation inputs

Keep the JSON job, plans, source responses and journal in a private task directory
outside this package and version control. No credential or cookie belongs in the job.
The [shared synthetic fixture](../tests/product-variants-fixtures.json) illustrates
the schema; its identifiers and dates are examples only.

| Field | Contents |
| --- | --- |
| `scope.operationUserId` | The independently verified operation identity and source store; this store owns the initial creation. |
| `scope.operationKey` | Stable task key, 8–80 ASCII letters/digits/underscores/hyphens. |
| `scope.storeIds` | Unique, explicitly authorized store IDs, including the source. “All stores” requires the current actual-store mapping, rather than a historical list. |
| `scope.groupKey` | Exact existing SPU/group string (`attribute5`). |
| `sources` | Full, fresh `/Product/FindProduct` envelopes for **every existing group member in every selected store**. Each contains `successed`, `product`, `moreSpecProducts` and `caseproductItems`. |
| `specifications` | Unique objects with `sourceUid`, `barcode`, `name`, `specification`, `retailPrice`, `memberPrices`; optional explicit `pinyin`. |
| `sourceUid` | Existing shared SKU UID to use for this variant's metadata and each store's cost/unit mapping. Record IDs remain store-specific. |
| `barcode`, `name`, `specification` | Exact new strings. For a requested suffix, build `source.barcode + suffix` without losing leading zeros; do not use the source alias as the new main barcode. |
| `retailPrice` | Nonnegative decimal, at most two decimal places and formatted length 9. |
| `memberPrices` | Explicit list of `{categoryUid, price, salable?}` for this **new** SKU. Use verified existing source-owner categories; omitted `salable` is 1. `[]` creates no explicit category prices. |
| `pinyin` | Optional exact search abbreviation; otherwise the source value is retained. |

IDs are decimal strings. Node reads raw JSON with the bundled lossless parser;
Python preserves integer precision and validates identity strings. Never supply a
rounded JavaScript UID. The source group needs exactly one default specification
per store, matching SKU UIDs across stores, ordinary stock-tracked products, valid
category/supplier/unit metadata and complete source responses. Virtual/minimum-unit
stock, case conversion, linked count-card/takeaway products, and non-default supplier
range overrides are outside this helper's verified projection. It stops on those
inputs instead of guessing their save fields. New groups from scratch remain the
separate native-form branch in [Products](products.md).

Creation sets new stock to **0**, enables the new variants, retains the existing
default and all existing stocks, and clears new alternate barcodes. Retail,
general member fallback and wholesale start at `retailPrice`, following the observed
new-spec form. Automatic grade-discount calculation is off for new variants; only
the explicit `memberPrices` supplied in the job are created. Individual-customer
overrides stay on the original product and are not inherited by a new SKU.

The source store supplies common catalog metadata for copied variants. Each target
uses its matching source SKU's purchase cost and the native copy's target-unit
mapping. Existing target metadata stays unchanged. Do not interpret
`attribute1`…`attribute10` as universal tax or price fields. Empty native
`shelfLife` and unset stock limits can be omitted by the lookup DTO; the helper
uses the observed empty/unset save values and preserves populated values.

Inventory reclassification, disabling originals, switching the default, receiving
and till-side synchronization require their own current authorization and verified
contracts. They are not side effects of this creation helper.

## Execution and verification

1. Prepare the job from current source responses and separately review stores,
   source UIDs, new names/barcodes, selected member categories and prices.
2. Bind `/Setting/Info` to `scope.operationUserId`. Check visible stores and reread
   every source. The writer rejects concurrent protected-field changes.
3. Search each proposed barcode across **enabled and disabled** products, including
   aliases. Paginate the native search, check its total, and read exact details;
   group-expanded search results are deduplicated. A search above 2,000 results or
   an incomplete page stops the operation. Any exact match blocks creation.
4. Write an exclusive mode-0600 journal before the first mutation. Submit
   `/Product/SaveProducts` once for the source: `productsJson` contains its unchanged
   existing default followed by the new zero-stock variants; `caseproductsJson=[]`,
   `specProductOrders=[]`, `isMulColorSize=false` are form fields.
5. Independently reread every new barcode, group and original. For each other
   selected store, submit `/Product/CopyNewProductsToStores` once with only the new
   products, `fromUserId=source`, `userId=target`, and the two empty relation arrays.
   The product entries have `id=0`, source `userId` and target-specific cost. The
   native operation maps target units. **Do not use `/Product/CopyProducts`: that
   separate operation copies a whole catalog.**
6. Require unique new main barcodes, shared new UIDs across stores, exact group
   membership, requested prices and positive member-category bindings, zero new
   stocks, preserved costs/units and unchanged source records/defaults. Recheck
   original membership associations, owner IDs, salability and individual prices.

The native writable projection serializes **one** membership key per price row.
An individual UID of numeric `0` **or string `"0"`** selects `categoryUid`. A
positive individual UID selects `customerUid`. Both zero, both positive or duplicate
bindings are rejected. Generated membership row IDs may change during a native save;
the category/customer UID, owner, amount and salability must remain correct.

An existing journal always invokes **read-only reconciliation**. It never resumes a
Save or a copy automatically, even when an acknowledgement was lost. The result
contains `verified`, exact `records`, `missing` store/barcode pairs, `replayAllowed=false`
and, on recovery, `readOnlyRecovery=true`. A timeout after a complete write can be
verified without another write. Partial results remain incomplete: use the recorded
scope and independently establish any missing action before a separately reviewed
continuation. Do not delete the journal or rename it to repeat the original job.

## Python variant helper

Python **3.10+**, standard library only. The bundled imports reuse the established
access resolver, request transport, private journal and HTML product-row parser.
`VariantSession` adds only the observed catalog routes to the existing session;
the read-only query helper's route set remains unchanged.

From the installed skill folder, prepare without login or business requests:

```bash
python3 -B scripts/product_variants.py --job "$privateJob" > "$privatePlan"
```

After review and authorization, use the documented owner setup:

```bash
python3 -B scripts/product_variants.py --job "$privateJob" --apply \
  --journal "$privateJournal" --origin "$trustedOrigin" \
  --store "$operationBlock" --expected-user-id "$operationStoreId" \
  --project-dir "$projectDir"
```

An existing authorized Python adapter can call `prepare_plan(job)` and
`execute_plan(api, plan, journal_path)` directly. `api.post(route, fields)` returns
lossless decoded JSON; `api.confirm_store()` independently returns `{userId}` after
verifying the operation identity. Do not relogin when that session is sufficient.
`product_variants.py` returns 0 for a verified result or plan, 2 for incomplete
reconciliation and 1 for input, access, schema or uncertain-write failure. Errors expose a code, not secret data.

## Retained Node implementation

Node.js **24+**, standard library only. Offline CLI:

```bash
node scripts/product-variants.cjs --job "$privateJob" > "$privatePlan"
```

Online execution reuses an existing authorized APIRequestContext-compatible request
channel. It has no standalone login or browser launcher. Imports are relative to the
installed skill, not the source repository:

```javascript
const fs = require('node:fs');
const {parseLossless} = require('./scripts/games.cjs');
const {preparePlan, executePlan, createVariantAdapter} = require('./scripts/product-variants.cjs');
const job = parseLossless(fs.readFileSync(privateJob, 'utf8'));
const plan = preparePlan(job);
const api = createVariantAdapter({requestContext, origin: trustedOrigin,
  operationUserId: plan.scope.operationUserId});
// After reviewing this plan under the current authorization:
const report = await executePlan(api, plan, privateJournal);
```

The adapter sends the observed form encoding, checks HTTPS/origin and operation
identity, blocks redirects and retries, bounds responses and parses 64-bit IDs
losslessly. Another verified transport may implement the same asynchronous
`confirmStore() -> {userId}` and `post(route, fields) -> JSON` interface. The bundled Node
script prepares plans offline and exposes `executePlan` as its online API. Each implementation owns its
journal fingerprint; do not exchange an in-progress journal between languages.

## Tests and evidence limits

Run from an isolated copy of this complete skill folder:

```bash
python3 -B -m unittest discover -s tests -p 'test_*.py'
node --test tests/*.test.cjs
```

Both versions consume the shared synthetic fixture. Tests cover zero stock, selected
stores, source/target costs and units, common metadata, exact UIDs, string/numeric
zero membership keys, individual overrides, owner identity, incomplete groups,
disabled alias collisions, edited plans, protected fields and uncertain-write
reconciliation. The Node suite also compares its full plan with the Python CLI.
Private captured DTOs were checked offline; they are not bundled fixtures.

The underlying native creation/copy contract has bounded historical execution
evidence. The newly packaged writers are tested offline; packaging does not replay
the completed business task. Minimum runtime versions, fresh bilingual discovery,
cross-model behaviour and native checkout remain unverified unless separately run.
