---
name: p9-pospal-web
description: >-
  Provide reusable PosPal web back-office operations as a foundational skill for
  higher-level P9 workflows and direct user tasks. Prefer verified business APIs,
  then a configured lightweight headless browser, then Tabbit control when needed.
  Load as a skill dependency when another workflow needs store and permission
  checks, live product attributes and stock by store, zero-stock multi-spec creation and store copies,
  store prices with current discounts and full-catalogue Normal price alignment,
  product creation and editing, barcodes, purchase approval and receipt,
  stock transfers, member CRUD and Games
  interests, price schedules, promotions, coupons and count cards
  (底层技能、银豹网页后台、London 总店、跨店查询、商品查询、查库存、商品数量、查价、价格、折扣、促销、会员价、门店售价、创建商品、更新商品、条码、多规格创建、Normal会员价全量核对、门店权限、商品规格、采购单、确认采购、采购入库、调货、会员增删改查、会员兴趣、调价单、优惠券、次卡).
  Scope is the web back office; native checkout automation is separate.
---

# P9 PosPal Web

## Purpose and language

Use the account's existing permissions to complete the requested web task and verify
the resulting business records. Creating, reading or installing this skill does not
request a business transaction. Accept English and Chinese; use the user's requested
output language, otherwise the primary language of the request. Preserve identifiers,
field names and menu labels. Use the same workflow in either language.

## P9 read access · London 一次登录，按店查询

**Use one London login for P9 reads and all three approved transfer stages.**
P9's London head-office account can
view information for London itself, Canary Wharf (CW) and Roman Road (RR/Bow).
Reuse an authorized London session or sign in once with the configured London
owner block (`master` in Store Operations). Query the requested stores through
that session. Do not log into CW and Bow separately for a cross-store lookup.
Respect any explicit account or session choice.

For CW ↔ RR/Bow transfers, keep London as the actor for creation, dispatch
and receipt. Bind the source, destination, outward and inward records separately.
See the [working transfer form](references/stock-flow.md#two-store-transfer).

Keep the **login identity** separate from the **data scope**. “Both shops” means
CW and RR. Include London records only when requested. Use each module's
store filter and verify the returned store or record ownership. If a view is
account-only, access is denied or a store is missing, report that limitation.
Read visibility gives no authority to write or to switch identities on failure.

## Quick lookup · 查库存、售价、折扣、条码

**Every price lookup covers both member prices and promotions (会员价格和促销活动),
even if the user asks only “多少钱？”**
Use the Python CLI's default price and discount check. For stock or barcode alone,
add `--no-discounts`. Keep discounts on for mixed price and stock questions.

For a read-only product question, use one live query for all requested attributes.
Reuse an available authorized request context via [Product query](references/product-query.md).
Otherwise, with a trusted project `.pospal-stores.json` and configured owner access,
run the [Python 3.10+ helper](scripts/query_products.py) directly from the project.
This command uses the configured shared London login for both shops. For just
one, keep only its `--store`. To include the head office add `--store london`.

```bash
python3 -B .agents/skills/p9-pospal-web/scripts/query_products.py \
  --store-map .pospal-stores.json --store cw --store bow --keyword "$productName"
```

- Replace `--keyword "$productName"` with `--barcode "$code"` for an exact main or alternate barcode.
  For several codes repeat `--barcode` in one London query. Each store gets one
  live promotion check for the batch. An alias never doubles the same SKU's stock.
  For known record IDs in **one** store, repeat `--product-id`. Use the installed
  script path if different. The helper reuses the login cookies in memory,
  queries stores concurrently and checks the parent, scope, paging and each
  detail. It skips the dashboard and settings pages for verified London reads.
  Do not add a separate login, browser, settings read or historical report search.
- Check `verified` and `complete` per store. Use `sellPrice` for P9 retail and `stock`
  for recorded inventory. Preserve zero. Treat missing values as unknown. Flag
  untracked or virtual stock and keep same-name SKUs separate by barcode.
  Never use `totalRecord` as units on hand.
  The default `--enable 1` filter can also return disabled records. Keep them
  and label the actual `enable` status. Use `--enable 0` to request disabled records.
- Lead with retail, then give the pre-promotion member prices from
  `discounts.membership` by grade. Group identical amounts and explicitly say
  when member prices equal retail. Flag unverified or restricted grades.
- Report `discounts.promotions` separately, including member-only promotions.
  State the offer, eligibility, payment,
  channel and any threshold, with the expiry when relevant. Separate staff and
  member offers from public pricing. Label calculated prices as estimates. Do
  not stack discounts or present a bundle total as the single-item price.
- Only report no matching offer for the checked scope when discount coverage
  is complete. If partial, give verified prices and conditions and flag what
  remains unknown. See [discount checks](references/product-query.md#price-and-discount-checks).
- For setup, unusual stock flags, partial results or errors, see
  [Product query](references/product-query.md). Stop on rejected access or identity
  mismatch. Never change accounts or replay a login to work around a failure.
  For writes and other operations follow the workflow below.

## Fast operations · 商品、调货、调价、采购、进货、会员

Use the [operations runner](scripts/operations.py) and its
[job examples and recovery steps](references/operations.md) first for supported
ordinary products, transfers, scheduled price documents, purchases and member CRUD.
Use verified business references and the exact user-authorized stage. Default mode
performs live reads only. Keep scoped JSON jobs private. Use `--apply` only for an
authorized write. Use `OperationBatch` in one process for related steps, retaining
each write's identity check, private journal and independent verification.
For scheduled prices supply `executeAt` in London time. Prefer the closed Monday
when the date is flexible. Verify the rule and live prices with `price.inspect`
before Tuesday opening. Keep any date and time explicitly requested by the user.
Never repeat an uncertain submission. Check the private journal and
reopen the affected records before further action.

## Reuse by higher-level skills

Business workflows can declare `p9-pospal-web` as a required dependency for their
PosPal web operations. The caller loads the installed skill through host discovery
or explicit `$p9-pospal-web` invocation, then reads only the relevant references.
Install the dependency separately in the same host; if it is required but unavailable,
pause the affected step and use the host's skill setup route.
Pass the authorized stores, operation, exact objects/fields/quantities and task scope,
plus non-secret project context. Reuse the existing request/session reference inside
the private runtime; do not put credentials or cookies in a shared manifest.

Keep business selection and domain rules in the caller. Reuse this skill's access,
API/browser priority, contracts and independent verification rather than copying
them into each business skill. Return the scoped verified result, side effects and
unresolved outcomes; the caller checks them before its next dependent step. An
uncertain write remains paused across skill boundaries and is never replayed by the
caller. A dependency does not extend the user's authorization or account permissions.

## Inputs and prerequisites

- Required for operations: the intended action, target store or stores, target objects
  and relevant quantities or field changes. Complete independent work before asking
  for a missing non-sensitive detail. Do not infer a receiving store from a prior task.
- Required: an authorized same-origin request session or the verified owner HTTP
  login contract, target store mapping and the operation's applicable business contract.
  A browser process is unnecessary for known direct HTTP operations.
- Use this order: **verified direct API → configured lightweight headless browser →
  Tabbit browser control**. Reuse an existing authorized agent/fingerprint/Playwright
  context's request channel at tier 1. Tier 2 may use an already configured Obscura,
  CloakBrowser or Playwright headless route; do not assume installation or claim speed
  measurements. Tier 3 applies only when the earlier tiers cannot complete that step,
  or the user explicitly chooses Tabbit. Load the chosen tool's installed guidance.
- For setup and operations outside the configured quick lookup, first read
  [Access and scope](references/access-and-scope.md) for credential aliases, private
  local fallback and test authorization. Keep credentials and cookies private.
- Existing Node helpers use Node.js 24+ standard library. The direct helper accepts an
  existing APIRequestContext or an installed Playwright 1.46+ `request.newContext()` factory;
  it never launches a browser. Another authorized in-memory HTTP/CookieJar transport
  may use the same contracts. See [Direct API](references/direct-api.md) for executable
  examples, encoding and independent readback. No persistent cookie export is needed.
- For an authorized immediate retail/member adjustment, use
  [Price schedule](references/price-schedule.md): Python is the primary prepare/apply
  CLI; the retained Node module serves an existing authorized adapter. Match exact
  affected stores and member categories, preserve other fields and keep the private
  once-only journal. Choose one implementation for the operation.
- For adding zero-stock variants to an existing ordinary group and setting their
  initial prices, use [Product variants](references/product-variants.md). Python is
  primary; retain the Node module/authorized request adapter. Supply all existing
  group members in each approved store, explicit new barcodes and selected member
  prices. Preserve source/default records and use the exact-new-product copy route.
  Existing product price changes continue through the price-schedule helper above.
- For a complete catalogue check or authorized Normal-price alignment to each SKU's
  current retail, use [Normal price audit](references/normal-price-audit.md). It covers
  explicit and missing-tier fallback differences, enabled/disabled scope, per-store
  batches and a final full rescan. Python is primary; retain the Node implementation
  for existing authorized contexts. Pass the verified Normal category owner separately
  from the operation and affected stores. Do not replay a completed adjustment when
  the current request is only to maintain or test the skill.

## Workflow for other operations

1. **Establish context.** Apply Access and scope and Direct API. Reuse the current
   request session or establish the verified owner HTTP session. Match the expected
   store and identity via the runner's authenticated selector or `/Setting/Info`
   as specified in Access and scope. Use the known API's actual
   result to check access; inspect a page only for an unresolved identity, interaction
   or unknown/drifting contract, following the three-tier order. Keep
   session credentials in memory; report non-sensitive aliases and capability results.
   Deliver requested member fields only through the authorized private output route.
   A missing menu is not permission to try another account.
2. **Choose the operation.** Read only the relevant reference below. Distinguish
   historical execution, page/static inspection, official instructions and a workflow
   still awaiting tenant validation using [Evidence](references/evidence-and-validation.md).

   | Requested work | Read |
   | --- | --- |
   | Product price, stock and attribute lookup only | [Product query](references/product-query.md) |
   | Product edit/create, extra barcodes, multi-spec or unit conversions, assembly strategy | [Products](references/products.md) |
   | Zero-stock variants in an existing group, selected-store copies and initial retail/member prices | [Product variants](references/product-variants.md) |
   | Purchase creation/confirmation, linked or independent receipt, two-store transfer | [Stock flow](references/stock-flow.md) |
   | Member lookup/create/edit/delete, custom fields or one Games interest | [Members and Games](references/members-and-games.md) |
   | Full catalogue Normal/default-price audit and authorized batch correction | [Normal price audit](references/normal-price-audit.md) |
   | Immediate retail and existing member-tier price adjustment | [Price schedule](references/price-schedule.md) |
   | Scheduled pricing, discount/package activity, owned coupon or independent count card | [Pricing and marketing](references/pricing-and-marketing.md) |
   | Other visible modules, missing setup, permissions or failure | [Access and scope](references/access-and-scope.md) |

3. **Prepare the exact change.** Read fresh objects through the applicable verified
   business API. Do not reopen the editor for every known operation. Observe that
   same form only when its contract is unknown or has drifted.
   Match store-scoped IDs without losing 64-bit precision. Establish the fields,
   stock, entitlements and related objects the requested action can affect. Apply the
   existing authorization; ask only if a necessary scope decision is still missing.
4. **Execute and reconcile.** Prefer the verified same-origin business API with the
   current identity and in-memory cookies. Preserve encoding, ownership and request
   protections. Submit each mutation once. Make new independent detail/list requests
   and, for inventory or entitlements, query the relevant ledger and balance.
   Use a page only for an interaction/UI-only branch or contract observation; return
   to API when possible. Switching tiers never repeats an uncertain save.
   Saving a definition is not evidence that a sale, redemption or receipt occurred.
5. **Hand over.** Report the result, verification and remaining gaps below. Keep all
   production information outside this package and version control. Do not import
   historical scripts, orders, account files, member records or browser state.

## Output and failure handling

Return a concise result in the user's language: target store alias and task scope,
completed actions, independent verification, and anything incomplete. For a discovery
task, include visible/readable/editable/blocked status by module. Use `Unverified` or
`待核对` for unknowns; label assumptions. Routine status uses counts and redacted aliases.
For an explicitly authorized member query/export, return only the requested fields
privately or deliver a controlled export to the approved destination. Keep unrelated
people/fields, credentials, coupon secrets and session identifiers out of reports,
logs and version control. Do not deny an authorized query merely because it concerns members.

On permission denial, rejected credentials or required missing setup, pause dependent
work and use the secure setup guidance in Access and scope. Do not switch to a more
privileged account or evade a control. A timeout, HTTP 500, blank body, unexpected
HTML or a lost browser connection can leave a successful write behind: read the
business outcome before any further mutation. Retry a failed read once after checking
the session; never automatically replay a write whose outcome is uncertain. Report
the partial result and unresolved state if independent reconciliation is unavailable.

## Completion checks

- The actual session, store and role match the request; only permitted controls were used.
- The saved result is independently read back, including full strings and exact IDs.
- Stock/entitlement changes reconcile to the requested units and affected objects;
  unrelated member fields, private fields and non-target objects remain intact.
- The response distinguishes backend state from an untested checkout/client outcome.
- Secrets and browser connection details stay private; requested member exports use
  only the approved fields/destination and never enter the skill package or logs.

## Example requests

- “Using the authorized PosPal session API, check this store's permissions and add an alternate
  barcode to the specified existing product without changing stock.”
- “请在银豹网页后台核对指定门店的采购单，按本批实收数量入库并回查库存。”
- “Check the stock and selling price of this product at both stores in PosPal.”
- “查银豹里这个商品两店各有多少库存、卖多少钱，同名商品保留条码。”
- “用 London 账号查总店、CW 和 RR 的库存，三处分别列出。”
- “Create and execute one immediate price schedule for these exact products in the
  two stores, changing retail and the selected member tiers while preserving other prices.”
- “把这几款指定商品在两店的售价及指定会员价调成同一个金额，开调价单并回查结果。”
- “Add two zero-stock variants to this existing group in the selected stores and set their initial retail and specified member prices.”
- “在指定门店的现有多规格组新增两个规格，条码加指定后缀，新规格按确认的售价和会员价建档。”
- “Audit every enabled and disabled product in the approved stores and align only
  mismatched Normal prices with each product's current selling price.”
- “全量检查指定门店所有商品，把不同于默认售价的 Normal 会员价修正，并回查其他价格和库存。”
- “For the selected member, change only the specified Games interest and verify that
  the complete custom value and other details are preserved.”
