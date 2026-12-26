# Price schedules, promotions, owned coupons and count cards

Use [P9 PosPal CLI](p9-pospal-cli.md) first for every step, including promotion
checks, previews, creation, scheduling, issue, sale, redemption and verification.
Check the installed capabilities for each action. Use the native contracts below
only for an authorized capability gap or unavailable CLI. Follow
[Access and scope](access-and-scope.md) for any remaining browser step.
Never repeat an uncertain write.
Navigation below comes from official instructions checked on 2026-11-27; it is
not itself a verified API or a tested save in this session. Apply [Access and scope](access-and-scope.md) to notifications, public
availability, financial actions, real members and related stock. Creation of a rule,
issue/sale of an entitlement and redemption are separate outcomes.

## Price schedules (调价单)

Use `prices list` to verify assigned stores and issuer, `products` for current
retail and the [CLI preview](p9-pospal-cli.md#price-previews) for a supported
proposal. A list or preview cannot establish execution or complete tier prices.

For a catalogue-wide Normal-versus-default audit or correction, use
[Normal price audit](normal-price-audit.md). This separately verified branch keeps
each SKU's own retail amount, handles missing Normal tiers and preserves discount
mode, salability and other grades across enabled/disabled store records.

For an explicitly scheduled document, the fallback jobs are
[price.create and price.inspect](operations.md).
Input London time and check the returned server time. Prefer a closed Monday
when timing is flexible. Confirm execution and actual retail and tier prices
before Tuesday opening. Pending schedules can run late. Never use the immediate
execution endpoint as a retry.

For the verified immediate retail/existing-member-tier branch, read
[Price schedule](price-schedule.md) for the exact Save → readback → Batch contract,
Python and retained Node helpers, private journals and full product checks.
Its observed execution on 2026-11-29 supersedes the earlier immediate mapping limit
below for that bounded branch only.

Official [price-schedule instructions](https://blog.pospal.cn/kb/2479) locate the page
under `商品 → 商品中心 → 商品调价单`. Select the operation store, affected stores,
exact products, requested retail/member/wholesale prices and immediate/scheduled
execution. Verify the tenant's time zone and the form's actual date/time semantics.
Do not interpret a displayed timestamp using the computer's time zone without proof.

Capture the full current price baseline through the CLI first, including each
member category/price tier. For a gap reuse an established schedule contract. If its
serialization is not established, observe the same editor via the approved fallback before
writing. A nominally unchanged member price can still write
per-category `presetPrice` values. Limit the change to authorized stores and fields.
Save once through the established channel, independently query the schedule and distinguish saved/pending/executed
from its actual state. Immediate mode can involve save followed by an execution
step; investigate partial success before any repeat.

After execution, independently read affected products and their actual price tiers.
A pending scheduled document proves scheduling only. The official guide describes
editing/deleting pending schedules and using a new adjustment to restore executed
prices; do not promise an undo. Backend readback does not prove a native checkout
notification or printed label, which is outside this web-only task.

Historical Windows evidence mapped the head-office editor without a local price write.
A separate Mac scheduled `Save` and later fresh state were observed, without `Batch`.
Immediate `Save → Batch` was only mapped in that earlier evidence; its exact
serialization and bounded execution were verified on 2026-11-29 as documented in
the linked reference. The 2026-12-19 P9 scheduled test verified London-to-server
conversion and actual retail and member prices after execution. One test took
about ten minutes past its requested time to show the new prices. This does
not establish a fixed delay. Cost changes, automatic all-grade discounts and
label synchronization remain outside that verified branch. Establish
missing contracts with observation; do not replay old tests or generalize state labels.

## Discounts, special prices and stepped offers

For a customer price question, use the read-only
[product discount check](product-query.md#price-and-discount-checks) together with
the current store price. No rule editor or promotion write is needed.

The official [older discount/special-price guide](https://blog.pospal.cn/kb/2195)
uses `营销 → 促销活动 → 打折/特价`. The [new stepped-offer guide](https://blog.pospal.cn/kb/28774)
uses the marketing toolbox's `梯度优惠` card/search. If no applicable verified API
contract is available, use these instructions for approved form observation. Follow the version actually
visible, rather than assuming the old and new forms serialize identically.

Define target stores/products, activity dates and time slots, eligible members,
channels, quantity/amount thresholds and stacking intent. Distinguish a discount
percentage from an amount off or fixed price: `8折` corresponds to an 80% price.
Inspect excluded products, per-member limits, payment restrictions and member
discount stacking. Use the live form's units and limits.

Save a draft when the form supports the requested draft. If only publish is offered,
treat it as activation with its actual reach. Keep notification/public channels at
the requested settings; do not send SMS or broaden stores to test configuration.
Reopen the activity and verify its conditions and participation detail. A saved rule
is not proof of final checkout pricing or stacking; use an authorized web preview or
isolated test if available, otherwise report that execution remains unverified.

## Package promotions (套餐)

Official [package instructions](https://blog.pospal.cn/kb/28778) use
`营销 → 工具箱 → 套餐促销`; a category is optional organization, not a prerequisite
to create unnecessary metadata. Use an established package contract for this gap.
Official navigation alone cannot prove a package-create request succeeded. If
the contract is missing, inspect that editor through the approved fallback and choose the
authorized components/choice groups, quantities and package price, then store,
date, member, channel and stacking limits. A promotion package differs from a
stock-conversion relationship and from a count-card package.

Verify component identity and quantities, required/optional choices and the live
rule for automatic matching versus explicit package selection. Preserve existing
components on edit. Save/publish only within the current activation scope, reopen
the package detail and verify all selections. A package rule in backend data does
not establish that separate scanned items automatically assemble into that package.
Do not switch to native checkout to prove it during a web-only task.

## Owned member coupons (自有优惠券)

Official [coupon instructions](https://blog.pospal.cn/kb/2082) include the older
`营销 → 优惠券` and newer `营销 → 工具箱 → 优惠券` routes. Find the current
create/edit, targeted-issue, quantity/detail and usage-log contracts/controls only
when they are not already established. Owned coupons
are in scope; they are not third-party voucher integration.

Before a write distinguish:

- Coupon **rule/type** and its owner, eligible stores/products/members and discount.
- Individual issued **code/instance**, holder, current status and entitlement.
- Issue/claim window versus usage validity; fixed dates versus days after issue.
- Creating/editing a rule versus issuing, selling, transferring, cancelling or redeeming.

Set the requested scope, thresholds, limits, stacking and validity. Do not enable
public claiming/sales or auto-issue as part of a private test. Issuing to a member
requires that exact holder and quantity; verify the resulting instance list separately.
Report requested member/coupon details privately, and keep codes and raw lists out of logs.

Verified normal-web rule saves used
`/Promotion/SavePromotionRuleWithPromotionCashBack`; cancellation used
`/Promotion/CancelCouponCodes`. The rule owner (`couponUserId`) may differ from the
operating store (`userId`). Use those applicable APIs for authorized coupon changes with
fresh rule/instance data. Inspect the form only for an unresolved/drifting contract. Do not copy old IDs or payloads.
The rule form used `promotionRuleJson`, `promotionCashBackJson` and
`calcProductSelectionRule`; retain their actual encoding and semantics. Cancellation
used repeated `codes[]`, `userId`, `promotionCouponUid` and `couponUserId`.
Independent reads include `/Promotion/LoadPromotionCouponCodes` and
`/CouponReport/ListCouponUseLog` / `SummaryCouponUseLog`; decode their JSON/HTML
envelopes and keep current store versus issuer scope distinct.
Historical evidence found no proven single-instance expiry edit. Editing a fixed-date
rule can affect already issued instances; do not use it to extend just one person's
coupon or extrapolate that behavior to relative validity.

For cancellation query the exact instance and eligible status, then independently
reread it after the known request. For usage/return requests use a verified web
contract. When missing inspect the actual controls via the approved fallback.
If execution is offered only in checkout, report the web lookup/configuration result
and that gap. Historical independent redemption versus checkout deduction differed;
do not equate “marked used” with a financial sale or assume cancelled payment restores
the coupon. Reconcile instance state, use log and any authorized stock/payment effect.

## Independent count cards (次卡)

Official [count-card instructions](https://blog.pospal.cn/kb/109) use
`营销 → 卡券管理 → 次卡` (industry menus can differ). For a product card choose the
actual single-use product; a package card uses an existing package. Define count or
unlimited use, price, validity, per-period limits and eligible scope. Inspect online
visibility and promotion-generated product side effects. Do not invent a course
enrollment dependency: independent count cards are a separate supported module.

Create/edit only requested rules. Reopen them and verify products/package, quantity,
validity and scope. Official guidance says use count cannot be edited after creation;
do not simulate a top-up by overwriting a used card. Distinguish rule definition from
a member's held entitlement and actual purchase/redemption.

Known member-entitlement reads include `/Customer/LoadCustomerPassProducts` (`number`)
and `/Customer/LoadCustomerPassProductChangeLogs` (`customerNumber`, date range and
the known filters). These establish holdings/history, not a verified rule-creation
or redemption writer. Use an authorized write contract when verified. Where only
official navigation is known, inspect the form through the approved fallback.
Use independent purchase/usage data requests after a write. If a web
role exposes purchase, issue or consume controls, establish that form's contract and perform
only the authorized action. If the available guide/control leads solely to native
checkout or a mini-program, report that boundary. Consumption can also deduct product
stock, even with the user's `void` test payment; verify rights and stock separately.

Before rule deletion inspect remaining member uses and links. Official guidance
describes irreversible rule deletion and a warning for outstanding uses. Do not clear
real entitlements to remove a test rule or substitute a refund/payment action. An
explicit refund is a separate financial scope with its own permitted web route.
