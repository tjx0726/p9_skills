# Full catalogue audit and Normal price alignment

Use this branch to find every scoped product whose Normal member price differs
from its own current `sellPrice`, and to correct those differences when authorized.
Use [P9 PosPal CLI](p9-pospal-cli.md) first for each operation, including
full scans, planning, authorized corrections and independent rescans. Check
current capabilities and require actual coverage of disabled records, missing
tier fallback and salability. Enabled inventory or a price estimate alone is
insufficient. Use the helpers below only for an authorized gap or unavailable
CLI. Preserve their internal checks and return to the CLI for the next step.
The Python audit helper is [normal_prices.py](../scripts/normal_prices.py); retain
[normal-prices.cjs](../scripts/normal-prices.cjs) for existing Node integrations.
Both implement the same audit, per-product plan, batch execution and verification.
Skill maintenance and offline tests do not request another production adjustment.

## Scope and price semantics

For the supplemental scan follow [Access and scope](access-and-scope.md) and
confirm `/Setting/Info` against the operation account. Pass an explicit approved
`storeIds` list. The visible selector, `/Account/LoadSubStoresWithGradeDDLJson`
with `withParent=true`, establishes visibility only. Do not silently add a head
office or infer a complete organization from that list.

Resolve the actual Normal category through current authorized tenant metadata.
Pass its exact decimal `uid`, `name`, `discount` and **`ownerUserId`**. The member
category can belong to the parent while a price row belongs to a branch: keep
category owner, operation store and affected store separate. Existing Normal rows
bind `customerUserId` to that category owner. New Normal rows require the same
binding, not an assumption that their owner equals the affected store.

The supported scope descriptor is private task data, not a secret configuration:

```json
{
  "operationUserId": "100",
  "storeIds": ["101", "102"],
  "includeDisabled": true,
  "normalCategory": {
    "name": "Normal", "uid": "800000000000000001",
    "ownerUserId": "100", "discount": "100"
  }
}
```

These are synthetic IDs. Obtain current values from the intended tenant; do not
reuse task history as the target scope. `includeDisabled` defaults to `true`. If
the user asks for all products, include enabled and disabled records; deleted
records are not covered by these two filters. An enabled-only run is a bounded
scope and must be labelled that way.

Compare money exactly to two decimal places without substituting RRP or cost:

- An explicit general Normal tier (`categoryUid` matches, `customerUid=0`) differs
  when its price differs from `sellPrice`, including a stored zero or a currently
  unused tier on a product using member discounts.
- Without an explicit Normal tier, a product using member-price mode
  (`isCustomerDiscount=0`) falls back to its general `customerPrice`. If that differs,
  add only a Normal tier at `sellPrice`; retain the general price and other grades.
  Missing fallback data is unresolved, not zero.
- Without an explicit Normal tier, a product using member-discount mode is left
  in that mode. This branch requires the verified Normal grade discount to be
  **100%**. A different grade discount requires a separate scope decision; the
  helper does not change the grade or claim checkout acceptance.

Zero retail is a valid target when the requested rule is Normal equals default
retail. Include those rows in the reviewable plan. Preserve disabled status and
existing `salable=0` restrictions. Do not turn on a product, change its discount
switch or update other grades to make its Normal price match.

## Complete audit and exact plan

1. For each approved store, query `/Product/LoadProductSummary` separately for
   `enable=1` and `enable=0` when included. Use empty keyword/category/supplier/tag
   filters, `groupBySpu=false`, and the established [product-query](product-query.md)
   field names. Load all `/Product/LoadProductsByPage` pages at 100 records per page.
   Check each page's expected count, unique record IDs/UIDs, and the final summary.
   Recheck the operation identity. The default limit is 1,000 pages per scope;
   hitting it stops with incomplete coverage rather than silently truncating.
2. For enabled products, use `/Product/QueryProductForPriceSchedule` with `userId`,
   `categoryUidsJson='[]'`, empty `supplierUid`, `keyword`, `createdDatetime`,
   `accurateKeyword=true`, `forceAccurateKeyword=false`. Parse `rowJson` attributes
   as lossless JSON without evaluating scripts. Require `productNum`, row count and
   the exact UID set to agree with the complete paged identity list. This query
   covers enabled products; it does not prove disabled coverage.
3. If that bulk result is too large or has incomplete coverage, use exact
   `/Product/FindProduct` reads for the already bounded enabled list. Other access,
   transport or schema failures stop; they do not authorize another account.
   Read all disabled products individually. Preserve leading-zero barcodes and
   64-bit IDs as strings.
4. Compute differences and read complete details for every candidate. Bind every
   detail to its record ID, store and UID, and compare its price/stock/cost
   projection to the bulk record. A conflict stops the audit. The snapshot contains
   complete coverage evidence, all product projections and full candidate details.
5. Prepare one-store batches from this snapshot, up to the configured size
   (default/maximum 100). Each row keeps `presetPrice=oldSellPrice=sellPrice` and
   `discount=100`, sets only Normal to that product's retail, and preserves every
   other serialized general tier. A missing wholesale price is a blank form value,
   not an invented zero. Full originals remain in the private plan for comparison.

The plan includes `changes` with identifiers, names, barcodes, store, old/new Normal
amounts and explicit/fallback reason, plus counts for distinct UIDs, store-product
records, zero retail, disabled records and inserted tiers. Counts across stores can
exceed the number of distinct SKU UIDs. Pagination and count checks are not a
transactional snapshot; concurrent replacements can still require a fresh audit.

## Execute and verify once

Read the immediate [price-schedule contract](price-schedule.md#observed-business-contract)
for form encoding and Save/read/Batch semantics. This member-only branch is separate
from the fixed-amount helper: it supports different retail amounts per SKU, unchanged
zero retail, missing Normal tiers and products retaining member-discount mode.

Before writing, verify the prepared plan by rebuilding it, perform a fresh complete
audit matching the reviewed snapshot, and read the batch's full originals again.
Use one operation key, one implementation and one private journal directory for the
whole operation. Search the scoped schedule list for each batch marker before Save.
The marker is an additional duplicate check, not a server lock; do not run concurrent
writers or use a new journal/key to force a retry.

The helper journals before each request, sends Save once, stores its returned ID and
independently verifies the saved rule's owner/stores/products/retail/member prices.
`syncPriceLabel` can be boolean `false` or numeric `0`; both mean disabled in the
observed DTO. Read `state` even when `execNow` is false. If the verified rule is
pending, journal and send Batch once; an already executed rule gets no second Batch.
After a lost Batch reply, independent rule and full-product reads can establish
completion. A lost Save ID remains unresolved and cannot be replayed.

Full-product comparisons allow only the requested Normal price, a correctly bound
new Normal row when needed, and the affected product's server `updatedDatetime`.
Preserve every other full field, including individual-member overrides, wholesale,
cost, stock, general member price, discount mode, salability and all timing rules.
Retail does not change, so a timing-price change is not an allowed retail echo here.
New tier IDs must be positive and its store/product/category/owner bindings must
match the reviewed inputs. Stop the sequence if a batch fails verification.

Finally repeat the full catalogue audit, require the same scope/identities, compare
all supported projections and require zero remaining Normal differences. Report
actual rule IDs/order numbers, state, counts, inserted tiers and any unresolved
side effects. Backend verification does not prove native checkout or client sync.

An existing journal runs **read-only recovery for the entire plan**, including known
rules and fresh product checks. It does not automatically execute a saved pending
rule or start an unsubmitted later batch. Partial/unknown records stop with a
reconciliation error. Keep the original key/journal, independently identify the
existing document, and recover only the confirmed missing step under current
authorization. Never delete a journal to bypass that stop. Runtime fingerprints
are not an interchangeable Python/Node recovery format.

## Python usage

Requires Python 3.10+ standard library and the bundled query/price helpers. Use an
authorized `AuditSession` (a narrowly extended `PriceSession`) or supply
`post(path, form)` and `confirm_store()` methods. The bundled `normal_prices.py` uses owner
HTTP login with memory-only cookies and clears its owned session on exit. Existing
authorized sessions may be reused for this gap. This helper lacks standalone staff login.

From the installed skill folder, keep all inputs/outputs outside the package in a
private task directory. Create a scope JSON from verified metadata, then audit:

```bash
python3 -B scripts/normal_prices.py audit --scope "$privateScope" \
  --origin "$trustedOrigin" --store "$operationBlock" \
  --expected-user-id "$operationStoreId" --project-dir "$projectDir" \
  --output "$privateSnapshot"

python3 -B scripts/normal_prices.py plan --snapshot "$privateSnapshot" \
  --operation-key "$stableTaskKey" --execution-time "$freshNativeImmediateTime" \
  --batch-size 100 --output "$privatePlan"
```

Review `summary` and `changes` against the user's authorization. `executionTime`
uses the fresh form's immediate timestamp format; this is not scheduled-time support.
When a new live correction is authorized:

```bash
python3 -B scripts/normal_prices.py apply --plan "$privatePlan" \
  --journal-dir "$privateJournalDir" --origin "$trustedOrigin" \
  --store "$operationBlock" --expected-user-id "$operationStoreId" \
  --project-dir "$projectDir" --output "$privateResult"
```

`--credential-file` optionally selects an already authorized private file. Credential
names, source precedence and reconnect instructions remain in Access and scope.
No password or cookie is a CLI argument. Outputs are created exclusively with private
permissions; a name collision does not overwrite an audit. Without `--output`, JSON
goes to stdout, so use only a private output channel.

## Retained Node usage

Requires Node.js 24+ standard library. The Node CLI supports offline `plan` and
`verify` with the same snapshot/plan/output fields. It deliberately borrows an
existing authorized request channel for online work rather than implementing a
second owner-login CLI. For offline planning replace the Python command with:

```bash
node scripts/normal-prices.cjs plan --snapshot "$privateSnapshot" \
  --operation-key "$stableTaskKey" --execution-time "$freshNativeImmediateTime" \
  --batch-size 100 --output "$privatePlan"
```

For an existing Playwright-compatible request context (no browser launch required):

```javascript
const normal = require(installedSkillRoot + '/scripts/normal-prices.cjs');
const api = normal.createAuditAdapter({
  requestContext: authorizedContext.request,
  origin: trustedOrigin, operationUserId: expectedOperationId,
});
const snapshot = await normal.scanCatalogue(api, reviewedScope);
const plan = normal.preparePlan(snapshot, stableTaskKey, freshNativeImmediateTime);
// Review/save plan privately and apply only within the current authorization.
const result = await normal.executePlan(api, plan, privateJournalDir);
```

A host may instead supply its verified same-session `post(path, form)` and
`confirmStore()` adapter. Save receives a list of name/value pairs with repeated
`rule[assignUserIds][]` keys. Preserve lossless JSON, trusted origin, form encoding,
no business redirects and no automatic retries. The built-in adapter explicitly
allows only this branch's routes and never disposes the borrowed context.

Both implementations export prepare, scan, execute, full-product and catalogue
verification functions. Offline `verify --snapshot "$before" --after "$after"`
compares captured audits. Exit 0 means a successful mode; exit 2 means a completed
verification with differences; exit 1 means input/access/contract/reconciliation
failure. Errors show codes/hints without raw responses or secret values. Python
argument errors and Node parser/filesystem codes can differ; shared business behavior
is tested. Do not switch implementations to repeat an uncertain write.

## Validation and limits

Run from an isolated copy of this package:

```bash
python3 -B -m unittest discover -s tests -p 'test_*.py'
node --test tests/*.test.cjs
python3 -B scripts/normal_prices.py --help
node scripts/normal-prices.cjs --help
```

[Shared synthetic fixtures](../tests/normal-price-fixtures.json) cover full paging,
disabled and zero prices, missing wholesale, existing/new Normal tiers, parent-owned
categories, private overrides, blocked salability, partial/oversized bulk fallback,
wrong stores/counts, uncertain Save/Batch, protected-field failures and no replay.
Six execution/recovery cases compare complete Python/Node outputs and decoded forms.

The underlying business contract was executed in a bounded authorized task on
2026-11-29. Both reusable implementations additionally passed **read-only** validation
against its full before/after artifacts. No production write was repeated to test
the packaged helpers. The new complete Python owner-CLI flow and concrete host/browser
adapters remain untested against production; minimum runtimes, other hosts/models,
live concurrent changes and checkout synchronization are not certified here.
