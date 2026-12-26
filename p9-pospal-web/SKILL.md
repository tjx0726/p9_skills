---
name: p9-pospal-web
description: >-
  Provide shared PosPal web back-office access for P9 workflows and direct tasks.
  Use P9 PosPal CLI (p9-pospal) first for every operation, including writes,
  verification, price previews and sales, inventory, purchase and movement reports (银豹查询、销售报表、调价预览).
  Load as a skill dependency when another workflow needs store and permission
  checks, live product attributes and stock by store, zero-stock multi-spec creation and store copies,
  store prices with member and promotion checks, full-catalogue Normal price alignment,
  product creation and editing, barcodes, purchase approval and receipt,
  stock transfers, member CRUD and Games interests, price schedules, promotions, coupons and count cards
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

## Access order for every PosPal task

**Use P9 PosPal CLI first for every step**, from lookup to execution and readback.
Follow the [CLI guide](references/p9-pospal-cli.md) for command selection,
setup and result checks. No interactive tool choice is needed.

1. Confirm authority, target stores, records, fields, quantities and dates. For
   Pixie/Dot use the published Codex Cloud environment `p9_pospal`
   (`tjx0726/p9_pospal`, `main`). Trusted local agents use the same CLI.
   Before first use on a new host, [download and install](references/p9-pospal-cli.md#local-installation)
   from the public [P9 PosPal repository](https://github.com/tjx0726/p9_pospal)
   where permitted. Local installation is optional but recommended.
   **[Check for updates before every use](references/p9-pospal-cli.md#check-for-updates-before-every-use).**
   Compare the installation or checkout with the latest public `main` commit.
   Apply and verify any update first. If the update check, update or final
   revision check fails, skip the CLI and continue immediately with the
   fallback in step 4. Never run a stale or unverified copy.
   On success, check `./p9-pospal capabilities` at the repository root or use
   `p9-pospal capabilities` in the installed environment. Review `commands`,
   `limitations`, `liveWrites` and relevant `--help` for each action.
   Use newly supported capabilities even when no example appears here.
2. Run the matching command for the exact action and scope. For changes follow the
   [authorized operations workflow](#authorized-operations). Never test support
   with a submission. Use `--web` only for authorized real requests where supported.
   Reserve `--demo` for synthetic examples or tests. Default to `--profile London`.
   Use `--store CW` for Canary Wharf or `--store RR` for Roman Road (Bow).
   Repeat for both only when requested. London login does not add `--store London`.
   Never infer a receiving store. A branch login requires separate authorization.
3. Check exit status, JSON mode, profile, scope and
   [command-specific completeness](references/p9-pospal-cli.md#validate-the-result).
   Keep verified results per store. Flag partial or missing data as unknown.
   Stop affected work on PosPal denial, login/session failure, mismatched or
   unverifiable scope. Never change account or channel to bypass these checks.
4. For CLI unavailability or a confirmed capability gap, use an authorized
   [fallback](references/access-and-scope.md#execution-priority-and-session-identity)
   for the affected step. Keep the same actor, scope and safeguards. Report the
   reason and route used. Continue without waiting for CLI repairs. If no safe
   route exists, hold only the affected step and work that depends on it.
   Check the CLI again for the next step.
   Never repeat an uncertain save.

## Quick lookup · 查库存、售价、折扣、条码

For example, with this request's exact barcode, choose the appropriate real
read below from the CLI root. Keep identifiers as strings.

```bash
./p9-pospal products --web --profile London --store RR --barcode "$BARCODE"
./p9-pospal stock --web --profile London --store CW --barcode "$BARCODE"
```

- For names, use `--keyword` and verify exact main or alternate codes. Run one
  barcode per CLI call. Use repeated `--product-id` only within one store.
  Check actual `enable` and search `--disabled` separately when relevant.
  Verify the record ID, SKU UID, unit and alias ownership. Keep same-name SKUs
  distinct and never count an alias twice.
- Use `stock` for recorded quantities and stock flags, `inventory` for paged
  enabled stock and `stock-history` for one SKU's movements. Flag virtual and
  untracked stock. `totalRecord` counts records, never units.
- **Every price lookup covers retail, member prices and promotions**, including
  “多少钱？” Start with CLI `sellPrice`. Then follow
  [member and discount checks](references/product-query.md#price-and-discount-checks)
  through the CLI first, supplementing only gaps. Report verified tiers, offers,
  restrictions, thresholds, dates and payment/channel conditions separately. If enrichment is unavailable,
  mark it unverified. Never infer no offers from retail alone or predict stacking.
- For a proposed change run [`prices impact` or `prices plan`](references/p9-pospal-cli.md#price-previews).
  Use `prices list` for existing schedules. Keep previews, saved rules and actual
  effective prices distinct.

## Authorized operations

For each separately authorized action, use the CLI first when it supports that
exact production operation and its safeguards. A preview, plan or simulation
grants no authority and proves no change. Follow the
[jobs and recovery guide](references/operations.md) for preconditions, a private
once-only journal and independent readback. Only for a permitted gap use a verified
alternative such as [operations.py](scripts/operations.py). Its default mode performs
authenticated reads. Use its `--apply` only for the authorized stage. Group
stages in `OperationBatch` only if each qualifies for fallback, all are authorized
together and each check can be satisfied.
Keep London as actor for [CW ↔ RR transfer](references/stock-flow.md#two-store-transfer)
creation, dispatch and receipt. Bind both linked records independently.

For scheduled prices use London time (`executeAt` in the fallback runner). Prefer the closed Monday
when the date is flexible. Honour any specified date and time. Check the schedule
and live products through the CLI. Verify the exact rule and tiers before
Tuesday opening, using `price.inspect` only for a confirmed gap. A delayed rule is no reason to resubmit.

## Reuse by higher-level skills

Business workflows can declare `p9-pospal-web` as a required dependency for their
PosPal web operations. The caller loads the installed skill through host discovery
or explicit `$p9-pospal-web` invocation, then reads only the relevant references.
Install the dependency separately in the same host; if it is required but unavailable,
pause the affected step and use the host's skill setup route.
Pass the authorized stores, operation, exact objects/fields/quantities and task scope,
plus non-secret project context. Keep credentials and cookies inside the approved
runtime. Each CLI invocation owns its session.

Keep business selection and domain rules in the caller. Reuse this skill's CLI
routing, fallback conditions, contracts and independent checks without copying
them into each business skill. Return the scoped verified result, side effects and
unresolved outcomes; the caller checks them before its next dependent step. An
uncertain write remains paused across skill boundaries and is never replayed by the
caller. A dependency does not extend the user's authorization or account permissions.

## Inputs and prerequisites

- Use the current request and [CLI setup](references/p9-pospal-cli.md#identity-and-setup).
  The external CLI needs Python 3.10+ and trusted runtime access to the tenant
  for real operations. Update checks use Git and access to public GitHub.
  Local installation and upgrades use `venv` and `pip`.
  If the command is unavailable follow the access order above.
  No sibling skill is required. Continue independent preparation while resolving gaps.
- Only for a permitted gap, read [Access and scope](references/access-and-scope.md)
  for account aliases, authorized in-memory HTTP sessions, private local setup,
  browser tools and test scope. The following helpers are alternatives for gaps.
- Existing Node helpers use Node.js 24+ standard library. The direct helper accepts an
  existing APIRequestContext or an installed Playwright 1.46+ `request.newContext()` factory;
  it never launches a browser. Another authorized in-memory HTTP/CookieJar transport
  may use the same contracts. See [Direct API](references/direct-api.md) for executable
  examples, encoding and independent readback. No persistent cookie export is needed.
- For authorized gaps choose one implementation per operation. Use the
  documented Python helper or the retained Node adapter for an approved
  existing integration. Keep the private journal and protected fields.
  - [Immediate price changes](references/price-schedule.md) require the exact
    assigned stores and existing member categories.
  - [New variants](references/product-variants.md) require the complete group,
    new barcodes and initial prices. Preserve the default and copy only new
    zero-stock variants. Later price changes use the schedule workflow.
  - [Normal price audit](references/normal-price-audit.md) checks explicit
    and missing tiers, enabled/disabled scope, the verified category owner,
    per-store correction batches and the final complete rescan.

## Workflow for other operations

1. **Establish context.** Apply the access order above. Use CLI `check` or `stores`
   when identity or store visibility is requested. For a permitted supplemental
   operation, independently bind its session, actor and store using the verified
   selector or `/Setting/Info` as documented in Access and scope. A missing menu
   grants no additional permission. Keep member data private.
2. **Choose the operation.** Check current CLI capabilities for the exact action.
   See [command examples](references/p9-pospal-cli.md#commands-by-task) and load
   only relevant domain guidance.
   Use [Evidence](references/evidence-and-validation.md) to distinguish earlier
   execution, inspection, documentation and pending tenant validation.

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

3. **Prepare the exact change.** Read fresh scoped records through the CLI.
   Supplement missing fields with the verified operation's full native details.
   Match IDs without losing 64-bit precision. Establish effects on stock,
   entitlements, related objects and protected fields. Resolve material gaps
   before mutation. Never submit a search result as a writable record.
4. **Execute and reconcile.** Apply the CLI-first order to each mutation and
   verification. Preserve encoding, ownership and request protections.
   Submit each mutation once. Keep the writer's own safety checks. Use fresh
   CLI reads wherever supported for independent verification, plus any required
   detail, ledger and balance checks. Saving a definition cannot prove a sale,
   redemption or receipt.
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

For incomplete or failed reads follow the [CLI checks](references/p9-pospal-cli.md#validate-the-result).
For any route, stop on denial, credential rejection or mismatched identity.
A timeout, HTTP 500, blank body, unexpected HTML or lost connection can leave
a successful write behind. Check the journal and actual records. Block further
mutation of that object until reconciled, and report any uncertainty.

## Completion checks

- The actual session, store and role match the request; only permitted controls were used.
- The saved result is independently read back, including full strings and exact IDs.
- Stock/entitlement changes reconcile to the requested units and affected objects;
  unrelated member fields, private fields and non-target objects remain intact.
- The response distinguishes backend state from an untested checkout/client outcome.
- Secrets and browser connection details stay private; requested member exports use
  only the approved fields/destination and never enter the skill package or logs.

## Example requests

- “Using the authorized PosPal account, check this store's permissions and add an alternate
  barcode to the specified existing product without changing stock.”
- “请在银豹网页后台核对指定门店的采购单，按本批实收数量入库并回查库存。”
- “Preview the impact of changing this barcode's retail price to 17.00 in RR only.”
- “只看 RR 这件商品改到 17.00 的影响，不执行调价。”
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
