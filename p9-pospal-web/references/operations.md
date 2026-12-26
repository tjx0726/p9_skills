# Supplemental operations · 银豹业务操作

Use [P9 PosPal CLI](p9-pospal-cli.md) first for **every step**, including each
authorized change and subsequent verification. If the CLI passes its update
check, inspect its capabilities and command help for the exact action.
The commands below illustrate lookups. Apply the same business checks
regardless of which route performs the action.

| Request | Steps to try through P9 PosPal CLI first | Evidence to verify |
| --- | --- | --- |
| Product | Look up (`products`, `categories`, `stock`), create, copy, edit or link | Full editable fields, alias conflicts, variant links and stock |
| Price | Check `products` and `prices list`, preview (`prices impact` or `prices plan`), schedule or execute | Rule details, full tiers, execution and effective prices |
| Transfer | Check `flows`, `movements`, `stock` and `stock-history`, create, dispatch and receive | Linked IDs, exact states, ledger and both balances |
| Purchase and receipt | Reconcile `purchases`, `flows`, `movements`, `stock` and `stock-history`, create, approve, receive and confirm | Full order lines, pending quantities, gifts, ledger and stock |
| Member | Scope `members` and `recharges` as requested, inspect and make authorized changes | Identity, protected fields and entitlements |

## Bundled runner for authorized gaps

Use this runner only for a confirmed capability gap or unavailable CLI under
[Access and scope](access-and-scope.md). For example, `price.inspect`,
`transfer.inspect`, `purchase.inspect` and `member.get` can supply missing details.
If the update check or upgrade fails, continue through this runner where
authorized. Check the CLI again for the next step. A PosPal failure, refusal
or incomplete search never justifies running a job. Keep mandatory checks
inside the writer even where a CLI read overlaps.

For an approved fallback run [operations.py](../scripts/operations.py) from the trusted project with Python 3.10+,
standard library and system time zone data. Use the [private store map](product-query.md)
with `sharedLogin` for London and configured owner blocks. The JSON job names **stores**,
never accounts, endpoints, credentials or cookies. Keep private inputs, outputs and journals
outside the skill repository and out of source control. Read the relevant business reference
before choosing a write. An automation request by itself authorizes no business transaction.

```bash
umask 077
ops="$skillRoot/scripts/operations.py"
python3 -B "$ops" --job "$private_job"
```

Use the installed skill folder for `skillRoot`. The command above performs
authenticated preflight only. It cannot establish write permission or completion.
For a separately authorized mutation with all prerequisites satisfied, use
`python3 -B "$ops" --job "$private_job" --apply` once for that stage.
For an existing authorized employee session keep its approved adapter and scope.
This runner requires separately approved owner HTTP access. It reuses an
in-memory London connection for cross-store reads. Some operations also open a scoped owner session for the
write. Confirm every required login and store is authorized before invoking the
runner, including any linked-store checks. Never change actor in response to failure.
Use a single array of homogeneous product jobs or member reads to share logins.
For related actions in one process use `OperationBatch` as shown below.
Bounded workers read independent documents, products and ledgers concurrently.
Each worker has a separate socket and a copy of the approved login in memory.
Workers cannot sign in or submit a write. Each
write has its own stable `key`. On failure `failedIndex` is zero-based, earlier entries
may have completed. Never retry the entire array.

## Job format

Save a JSON object in a private file (mode 0600). All examples are synthetic.
Use a unique non-personal business key of 8–64 ASCII letters, digits, underscores or
hyphens for each distinct write. Keep it stable during recovery. Keep IDs, member
numbers and barcodes as exact strings, prices as decimal strings, quantities as integers.
Example aliases `london`, `cw`, `bow` refer to the project map. Substitute the actual
verified mapping, scope, time, amounts and references for the current request.

## Products · 建档、更新、一品多码

Read [products](products.md). Use the intake workflow for product identity and
all-store coverage. A `template` is a verified ordinary, unitless product. Only its
category, default supplier, discount mode and base unit are reused. Review those
choices and all initial prices. A missing description stays empty. A create checks
all mapped stores for main and alternate barcode conflicts, including disabled
SKUs. Do not run it without read authority for that full mapping.
Use one London creation and separate `product.copy` jobs for approved targets to
retain the business UID. No branch receives London stock. A copy requires zero source
stock. Never recreate an existing shared SKU to fill in a missing branch.

```json
{"action":"product.create","key":"demo-new-01","store":"london","template":{"barcode":"TEMPLATE-01","id":"100","uid":"500"},"product":{"barcode":"000101","name":"Example game","buyPrice":"10.00","sellPrice":"20.00","sellPrice2":"20.00","customerPrice":"20.00","aliases":["ALT-0101"]}}
```
```json
{"action":"product.copy","key":"demo-copy-01","store":"cw","source":{"barcode":"000101","id":"101","uid":"501"}}
```
```json
{"action":"product.update","key":"demo-edit-01","store":"cw","target":{"barcode":"000101","id":"102","uid":"501"},"set":{"description":"Two-player edition","addAliases":["ALT-0102"]}}
```

Use returned IDs from creation. Supply `id` and `uid` with the main barcode whenever
known to read the row directly. An update requires all three. Allowed changes are
`name`, `description`, `pinyin` and additive `addAliases`. Creation also accepts
`customerPrices` entries with `categoryUid` and `price`. Never route a stock adjustment
or a price change through a description edit. For grouped variants use the existing
[variant helper](../scripts/product_variants.py). Packaging relationships, special
supplier ranges, multiple units, batch/serial and virtual products require their own
verified contract.

## Scheduled price document · 创建预约调价单

```json
{"action":"price.create","key":"demo-price-01","stores":["cw","bow"],"executeAt":"2030-02-11 12:00","lines":[{"barcode":"000101","old":"20.00","price":"21.00","tiers":{"600":"19.00"}}]}
```

Use **Europe/London** for `executeAt`, with minute precision. When timing is
flexible, P9 normally chooses a closed Monday to allow for processing before Tuesday
opening. Check exceptions to the closure. Honour a specified date and time.
Do not invent an execution time for a draft.

The P9 runner reads `dbRule.createdDatetime` from the fresh
`/Product/ProductPriceScheduleOrder` form and checks it against Asia/Shanghai
within 60 seconds of the request window. A mismatch stops submission. Convert
the requested instant using the **target date's** time zones. London noon is
20:00 server time in winter and 19:00 in summer. Check for date rollover.
Ambiguous or nonexistent London times are rejected. Do not add a fixed offset,
pre-convert the input, or apply this clock to unrelated documents.
For an older unsent job where someone already entered the server wall time,
restore the requested London time before previewing. If a key has a journal
or a rule already exists, inspect that record instead of resubmitting it.

Review `executeAt`, `timeZone`, `serverExecuteAt`, `serverZone` and store scope.
Saving a scheduled rule never calls the immediate execution route. Verify the
pending state and unchanged prices. The backend can process a schedule late.
After the intended time, use the original lines, stores and London execution time
with the returned `ruleId` and original key as `operationKey` for a read-only check.

```json
{"action":"price.inspect","operationKey":"demo-price-01","ruleId":"401","stores":["cw","bow"],"executeAt":"2030-02-11 12:00","lines":[{"barcode":"000101","old":"20.00","price":"21.00","tiers":{"600":"19.00"}}]}
```

Confirm `state=executed` and `livePricesVerified=true` before reporting success.
If pending, check again before opening. If prices disagree, reconcile that rule
and the exact products. Never create a replacement on delay alone.
For authorized immediate change use the existing
[immediate price workflow](price-schedule.md), which can execute the rule.

`tiers` is optional. Omit it for retail only. Only existing, ordinary, salable
category prices can be adjusted. The current tier set, old retail, wholesale and SKU
must agree across stores. Split different baselines into separate scoped jobs. Pass
optional `refs` per line, e.g. `{"cw":{"id":"102","uid":"501"}}`, for faster lookup.

## Transfers · 调货

Use [the verified form](stock-flow.md#two-store-transfer). Keep London as the
actor for creation, dispatch and receipt. Keep the source and destination store IDs on
the documents. Define the stores and the *same exact reviewed lines* each time.
Provide the authorized cost in the transfer unit, with the matching valuation basis
(`last` for last purchase price, `average` for average). Never infer the valuation from retail.

```json
{"action":"transfer.create","key":"demo-move-01","source":"cw","destination":"bow","reference":"MOVE-DEMO-01","valuation":"last","lines":[{"barcode":"000101","quantity":2,"cost":"10.00"}]}
```
```json
{"action":"transfer.dispatch","key":"demo-send-01","source":"cw","destination":"bow","outId":"201","outUid":"601","number":"MOVE-201","lines":[{"barcode":"000101","quantity":2,"cost":"10.00"}]}
```
```json
{"action":"transfer.receive","key":"demo-arrive-01","source":"cw","destination":"bow","outId":"201","outUid":"601","number":"MOVE-201","inId":"202","lines":[{"barcode":"000101","quantity":2,"cost":"10.00"}]}
```

Use actual returned IDs and number, and confirm physical receipt before the last step.
`transfer.inspect` needs `source`, `destination`, `outId` and `lines` only. For each
line optional `sourceRef` and `destinationRef` supply that store's `id` and `uid`.
A known transfer inbound can be type 12 or 15. Require the outward type 13, linked
previous/next IDs, same order number, both store IDs, UID, quantities and prices.
Check both stocks at each step and the movement ledger at each confirmation.
Stop on combined workflow or unexpected state. Never force flags or compensate
with a reverse transfer.

### Reuse the writer session for related actions

Each runner process closes its session. Batch only stages authorized together
that each qualify for this fallback. To do so, import
`operations` from the installed scripts folder in a single short-lived Python
process. Pass validated private jobs and fresh results. This example assumes
creation and dispatch are both approved. Only confirm an actual receipt when
authorized. Keep the receipt job separate if the goods arrive later.

This example assumes a host-supplied `verify_stage(action, result)` that
raises on missing or inconsistent evidence. It runs the supported independent
CLI reads from the table above, including linked flows, movements and both
stocks as applicable, and checks the remaining native details. The CLI and
writer maintain separate sessions. If no such check is available in the
process, run one stage at a time and verify it before starting the next.

```python
from operations import OperationBatch

with OperationBatch(project) as batch:
    created = batch.run(create_job, apply=True)["results"][0]
    verify_stage("transfer.create", created)
    links = {k: created[k] for k in ("outId", "outUid", "number")}
    scope = {k: create_job[k] for k in ("source", "destination", "lines", "days") if k in create_job}
    dispatch = dict(scope, **links, action="transfer.dispatch", key=dispatch_key)
    sent = batch.run(dispatch, apply=True)["results"][0]
    verify_stage("transfer.dispatch", sent)
    if receipt_authorized and physically_received:
        receive = dict(scope, **links, action="transfer.receive", key=receipt_key, inId=sent["inId"])
        received = batch.run(receive, apply=True)["results"][0]
        verify_stage("transfer.receive", received)
```

Use distinct stable keys. The context rechecks the project map and parent scope
between calls, submits sequentially and closes all sessions on exit. A failure
ends the sequence. Reopen the records and journal before any further action.

## Purchases · 建单、确认、部分或全部进货

Read [stock flow](stock-flow.md) and use the receiving workflow for source and cost
approval. For this ordinary GBP net-cost branch, create from the store form defaults.
Use the true external reference when available, otherwise a stable batch reference.
For every receipt give its distinct delivery reference, actual paid and gift units,
and **already received** paid and gift quantities from `purchase.inspect`. Include
only arriving lines. Optional `ref` is the target product's `id` and `uid`.

```json
{"action":"purchase.create","key":"demo-order-01","store":"cw","supplierUid":"701","reference":"DEMO-ORDER-01","basis":"GBP-net","lines":[{"barcode":"000101","quantity":6,"gift":1,"cost":"10.00"}]}
```
```json
{"action":"purchase.inspect","store":"cw","supplierUid":"701","purchaseId":"301","number":"PO-301"}
```
```json
{"action":"purchase.confirm","key":"demo-approve-01","store":"cw","supplierUid":"701","purchaseId":"301","number":"PO-301"}
```
```json
{"action":"purchase.receive","key":"demo-receive-01","store":"cw","supplierUid":"701","purchaseId":"301","number":"PO-301","reference":"DELIVERY-DEMO-01","lines":[{"barcode":"000101","quantity":2,"gift":1,"cost":"10.00","receivedPaid":0,"receivedGift":0}]}
```

Use the real internal number from the order. Supply `days` (1–180, default 30)
for the relevant document history on purchase and transfer jobs. Include all possible
matches. A reference search inside this window cannot exclude differently labelled
orders or older history. Reconcile those before submitting. Review store, supplier,
lines and costs before approval. Already approved orders skip audit. Direct receipt
requires an approved order, no unresolved inbound and a compatible confirmation workflow.
Only allow `allowSupplierFill:true` when assigning the missing default supplier is in
scope. Receiving can update purchase costs. Check the linked receipt, paid and gift
counts, movement ledger and inventory. No payment action is included. Use separately
verified workflows for multi-area, staged/quality, tax, converted units and other
special orders. A header approval does not receive stock.

## Members · 会员增删改查

Read [members and Games](members-and-games.md). Use exact member number and record
owner. With shared records, use the confirmed owner and review sharing separately.
Use `member.get` only for authorized detail gaps. Private output is mandatory. Example invocation is
`python3 -B "$ops" --job "$private_job" --out "$new_private_file"`.
Only the requested fields are written to a new mode-0600 JSON file.

```json
{"action":"member.get","store":"london","number":"DEMO-001","fields":["id","uid","name","email","customerCategoryUid"]}
```
```json
{"action":"member.create","key":"demo-card-01","store":"london","number":"DEMO-001","categoryUid":"801","profile":{"name":"Example Member","email":"demo@example.invalid"}}
```
```json
{"action":"member.update","key":"demo-profile-01","store":"london","number":"DEMO-001","uid":"901","set":{"remarks":"Example preference"}}
```
```json
{"action":"member.contact","key":"demo-name-01","store":"london","number":"DEMO-001","uid":"901","set":{"name":"Example Name"}}
```

Creation uses the current category, zero balance and points. It checks number and
any supplied phone across enabled, disabled and expired members. After creation it
checks the current Games definition and initializes an unset field to the complete
all-zero value. If this second step fails, preserve the member. Read back the exact
UID and use `member.initialize` only for an authorized unset value with the same
identity fields as `member.update`, omitting `set`. Existing interest changes use
the Games helper. A basic update supports `email`, `remarks`, `address`, `qq` and
unambiguous Gregorian `birthday`. Use `member.contact` for name or phone on an
ordinary card. Special credentials, linked accounts, credit, rights and unsupported
fields require their own workflow. No password, recharge or redemption jobs.

`member.delete` accepts one exact record. Include `store`, `number`, `uid`, row `id`,
`key` and a `review` object. Require explicit authorization to retire this number.
Check shared-store impact, active coupons, count cards, linked rights and history
against current evidence first. Only then set `sharedScope`, `noCoupons`,
`noCountCards`, `historyChecked` and `numberRetired` to true individually. Those flags
record the operator's review. They do not perform an entitlement audit. Balances,
points and credit are checked separately. No bulk deletion or automatic rights cleanup.

## Recovery

Each submission records an exclusive private `.pospal-operations/<key>.jsonl` under
the trusted project, with a fingerprint, stages and selected document IDs. Keep this
directory private, outside version control. Use one project for the same operation.
On a lost reply the runner attempts readback and never resends. An existing key blocks
another submission even after failure. Read the journal, then use the CLI reads in the table and independently reopen
the affected member, product, price schedule, purchase or transfer. For a missing ID
search the relevant list by reference, operation key and time. Reconcile each store,
ledger and outstanding quantity. Never change keys to bypass uncertain state.
Local journals do not serialize other users or machines. A new operation needs
its own reviewed scope. A failed verification can follow a successful server write.
