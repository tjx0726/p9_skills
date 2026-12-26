# Immediate retail and member price schedules

Use [P9 PosPal CLI](p9-pospal-cli.md) first for every step, including native
form collection, preview, saving, execution and verification. Check current
capabilities separately for immediate and scheduled requests. For example, check
`products`, then use `prices impact` for an estimate or `prices plan` with a fresh
compatible native job. For this plan include one seed per assigned store/SKU.
Protect any additional unassigned issuer copies during execution. A preview
neither authorizes execution nor establishes that a schedule exists.

The helpers below are alternatives only for an authorized gap or unavailable CLI.
For a scheduled action the fallback [scheduled job](operations.md) accepts London
time, checks the scheduler clock and converts the target date before saving.
Verify assignments and actual prices via the CLI first. Use `price.inspect` only
for missing rule or tier coverage. Never send a scheduled rule to Batch.

Use this contract for an authorized immediate adjustment to existing products and
existing explicit member-category prices. Product selection, affected stores and
member categories come from the current task. Installing this helper authorizes no
price change. Read [Access and scope](access-and-scope.md) before access and use
[Product query](product-query.md) to distinguish similarly named versions first.

For initial prices while creating new variants, use the separate
[Product variants](product-variants.md) Python/Node helpers. After creation, use
fresh IDs and native price-form rows with this schedule workflow for later changes;
do not recreate or copy a SKU to change its price.

For a full-catalogue Normal-to-retail alignment, use the separate
[Normal price audit](normal-price-audit.md) helper. Its verified member-only branch
supports per-SKU retail amounts, unchanged zero retail and missing Normal tiers;
the fixed-amount helper below retains its existing narrower input limits.

## Scope and preparation

The operation account/store owns the document; `assignUserIds` are the stores whose
products change. These sets can differ. A head-office session does not imply a
head-office price change. Bind each product's record ID, exact UID, store and barcode.
Preserve 64-bit IDs as decimal strings, including category `txtUid` values; browser
numeric `uid` values may already have lost precision.

Resolve requested monthly/yearly memberships against the tenant's current category
names and exact IDs. `Normal` can have its own explicit product price. Include it
only when authorized; do not infer that changing retail changes every member tier.
Keep other member prices, individual-member overrides, wholesale, cost and stock.

Capture the fresh native form's `{rule, items}` and full `/Product/FindProduct`
baseline for every affected store-product pair. Include unassigned operation-store
copies when available to verify that those records remain unchanged. The helper
requires all explicit general-category prices to match the form across assigned
stores. If they differ, stop and prepare separate correctly scoped documents rather
than copy one store's non-target prices over another's.

Only immediate `timeType=0`, `executionType=0`, a new `rule.id=0`, and rows with
`tmpIsCustomerDiscount=false` are implemented. Scheduled changes, all-grade automatic
discount calculation, adding missing member tiers, cost changes and price-label
updates need a separately verified contract. Missing Normal tiers are covered only
by the linked Normal audit branch. Do not pass unsupported fields to this helper.

## Observed business contract

The immediate flow below was executed and independently verified in a bounded
authorized tenant task on 2026-11-29. Other branches retain their earlier evidence
limits in [Pricing and marketing](pricing-and-marketing.md#price-schedules-调价单).

1. Confirm the operation identity through `/Setting/Info`. Read every scoped
   `/Product/FindProduct` by record ID and verify returned `id`, `uid`, `userId`.
2. Prepare the native rule fields `id`, `userId`, `assignUserIds`, `timeType`,
   `executionType`, `executionTime`, `remark`. Add one stable task `operationKey`
   to the remark. Keep the same key and journal when reconciling this operation.
3. Prepare each `productDiscounts` row with `barcode`, `productUid`, `discount`,
   `oldSellPrice`, `presetPrice`, `sellPrice2`, `oldStock`, `oldBuyPrice`,
   `tmpIsCustomerDiscount`, `productCustomerPrices`. Set `presetPrice` to the
   requested retail amount and selected tier `price` fields to the requested member
   amount. Preserve all other tiers. The supported helper uses one requested amount
   for retail and the selected categories. `discount` is the new/old retail
   percentage, rounded half-up to two decimal places; it is not the member price.
4. POST `/Product/SaveProductPriceSchedule` once. Its URL-encoded fields are
   `rule[id]`, `rule[userId]`, repeated **`rule[assignUserIds][]`**, the other rule
   fields in the same bracket form, and **`productDiscounts` as JSON text**.
   Do not serialize the store array as one string or use `productJson`.
5. Require a successful envelope and record `ruleId`. Independently POST
   `/Product/FindProductPriceSchedule` with `ruleId`. Verify operation/assigned
   stores, every product UID, retail and every serialized member price. Saved
   products use `productTxtUid`; tiers use `customerCategoryTxtUid`. State `0`
   was observed as saved/pending; state `1` was observed as executed, including the
   matching tenant list label. These values apply to this verified contract only.
6. If that verified new rule is still state `0`, POST
   `/Product/BatchProductPriceSchedule` with `id=ruleId` once. Save success or
   `execNow=true` alone does not prove execution. Read the rule again, then every
   scoped product. `/Product/FindProductPriceScheduleAssignment` with `ruleId`
   returns assigned store names, not per-store execution proof.
7. Require state `1`, requested prices in every assigned store, and no unexpected
   full-record differences. The comparison permits the assigned product's server
   `updatedDatetime` and its strictly recognized default timing DTO price echo.
   That echo is only a row whose `id`, `uid`, `userId`, `productUid` are all zero,
   whose minute fields are zero and whose old `excessAmount` equals old retail.
   Real persisted timing rules remain protected. Compare stock, cost, wholesale,
   individual/member prices and unassigned source records as part of the full record.

`executionTime` must come from the fresh form in its native format. Immediate mode
does not establish scheduled-time semantics. A tenant's generated order timestamp
can differ from the browser date. The helper's plus/minus two-day list window is
for duplicate lookup, not a time-zone conversion or a scheduling guarantee.

## Python immediate schedule helper

Use [scripts/price_schedule.py](../scripts/price_schedule.py) with Python 3.10+
standard library. It imports the bundled `query_products.py` access/session code;
that query session remains read-only. The `PriceSession` subclass explicitly adds
the five schedule routes above. No Playwright or browser installation is required.
Existing authorized Python sessions can supply the same method interface in memory;
`price_schedule.py` uses owner login. This helper lacks standalone staff login.

Keep the job, journal and full product baselines in a private task directory outside
the skill and version control. The job has these fields:

| Field | Required contents |
| --- | --- |
| `source` | Fresh native `{rule, items}` using the exact supported fields above. |
| `scope.operationUserId` | Expected owner/operation store ID. |
| `scope.assignUserIds` | Unique affected store IDs only. |
| `scope.products` | Unique `{uid, barcode}` identities, exactly matching form rows. |
| `scope.categoryUids` | Existing explicit member tiers authorized for this change. |
| `scope.operationKey` | Stable task key, 8–80 ASCII letters/digits/underscores/hyphens. |
| `price` | Nonnegative amount with at most two decimal places; formatted length at most 9. |
| `productSeeds` | Exact `{id, uid, userId}` for all assigned pairs, plus optional unassigned operation-store copies. |

The shared [synthetic fixture](../tests/price-schedule-fixtures.json) illustrates
the source/scope/product shapes. Its fake IDs and timestamp are not live job data.

From the installed skill folder, prepare a reviewable plan without login or writes:

```bash
python3 -B scripts/price_schedule.py --job "$privateJob" > "$privatePlan"
```

Before using this fallback, check current CLI execution support. Require a
separately authorized write and reconcile the preview against current authority
and a fresh baseline.

```bash
python3 -B scripts/price_schedule.py --job "$privateJob" --apply \
  --journal "$privateJournal" --origin "$trustedOrigin" \
  --store "$operationBlock" --expected-user-id "$operationStoreId" \
  --project-dir "$projectDir"
```

`--store` selects the operation credential block, not an affected-store override.
`--credential-file` optionally selects an already authorized private file. Credential
names, runtime/binding/local precedence and reconnect guidance remain in Access and
scope. Secret values are never CLI arguments. Set private output permissions before
redirecting a plan; it includes the supplied business baseline.

Default output is the prepared plan. Applied output includes `ruleId`, `orderNumber`,
`state`, record counts, `verified`, `executed`, mismatched product IDs and
`replayAllowed:false`. Exit `0` means preparation succeeded, or an applied operation
was executed and verified; `2` means a readable incomplete/unverified outcome; `1`
means input/access/contract or reconciliation failure. Errors emit a stable code
and reconciliation hint without raw responses or exception details.

## Retained Node implementation

[scripts/price-schedule.cjs](../scripts/price-schedule.cjs) uses Node.js 24+ standard
library. Retain it for an existing authorized Node/browser request integration. It
exports `preparePlan`, `saveForm`, `verifyBaseline`, `verifyRule`, `verifyProducts`
and `executePlan`; it is a module, not a second standalone login/write CLI.

```javascript
const prices = require(installedSkillRoot + '/scripts/price-schedule.cjs');
const plan = prices.preparePlan(job.source, job.scope, job.price);
// Review plan, then use this operation's existing authorized adapter only once.
const result = await prices.executePlan(adapter, plan, job.productSeeds, privateJournal);
```

The adapter must provide `confirmStore()`, `readProducts(seeds)`, `readRule(id)` and
`post(path, form)` using the same authorized operation identity. `readProducts`
checks each returned record/store/UID. For Save, `form` is a list of name/value
pairs preserving repeated bracket keys; other forms are objects. Preserve trusted
origin, request protections, no business redirects and lossless JSON parsing from
the bundled direct helpers. The existing read-only query client deliberately does
not permit schedule writes; do not turn off its allowlist to build this adapter.

Both implementations share plan/wire/verification and recovery behavior. Python
has the documented owner HTTP CLI; the retained Node writer needs this supplied
adapter. Use **one implementation and one journal per operation**. Do not treat
runtime-specific journals as an interchangeable cross-language recovery format.

## Uncertain results and duplicate protection

Start readback with CLI `prices list` in the relevant window and `products` in
each target store. Verify full rule state, protected fields and tier prices using
the checks below. Never repeat a submission to make the two sources agree.

The writer saves a private journal before each consequential request and records
the returned rule ID before execution. It never repeats Save or Batch. Existing
journals allow independent reads only: a saved rule is not automatically executed
on rerun, even if it still appears pending. If Save's ID was lost, or a journal is
damaged or does not match the plan, stop with `RECONCILE_REQUIRED`.

Preserve the journal and operation key. Search the scoped schedule list through
`/Product/LoadProductPriceScheduleList` using `userId`, `beginDatetime`, `endDatetime`
and the first product barcode as `keyword`; inspect the returned HTML for the key,
then independently read a matched rule and all products. Do not assume the list's
keyword searches remarks. Recover only the confirmed missing step under the current
authorization; do not remove the journal or create a replacement to force a retry.

The list marker is an additional duplicate check, not a server idempotency key or
distributed lock. Do not run concurrent writers or change the key/date window to
repeat a task. A timeout after Batch can still count as completed when independent
rule/product reads prove the exact executed result. Any side effect or unavailable
readback remains unresolved. Backend verification does not certify native checkout,
physical scans, label printing or client synchronization.

Run both implementations' synthetic suites from an isolated package copy:

```bash
python3 -B -m unittest discover -s tests -p 'test_*.py'
node --test tests/*.test.cjs
python3 -B scripts/price_schedule.py --help
```

Shared fixtures cover one Save/Batch, read-only recovery, Save uncertainty, Batch
uncertainty before/after execution, concurrent price conflicts, duplicate markers,
protected stock and real timing-rule side effects. The new reusable writers were
not reapplied to production for testing. Their pure prepare/verification functions
also passed against the completed task's private real DTOs; those records stay
outside this package. Runtime-specific browser adapters and minimum runtime versions
have not each received a live writer test.
