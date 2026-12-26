---
name: p9-pospal-product-intake
description: >-
  Match a delivery's confirmed product scope to PosPal SKUs, distinguish reuse,
  alternate barcodes, genuine new specifications and new products, maintain the
  authorized catalog across all actual stores, and hand off a verified SKU manifest.
  Use for booster box and pack setup, 商品匹配、商品建档、一品多码、多规格、
  大小商品换算、新版组装拆分、补充包盒拆包、新品全门店同步.
  Requires p9-pospal-web and uses P9 PosPal CLI first for every PosPal operation.
  Start with reconciled delivery evidence or sufficient supplied facts.
  Purchasing and receipt are a separate downstream workflow.
---

# P9 PosPal Product Intake

## Purpose and language

Turn this batch's confirmed scope into verified store-specific product mappings and
catalog changes. This skill ends at product verification and handoff; creating a SKU
does not receive goods. Accept English/Chinese and use the requested output language,
otherwise the user's primary language. Preserve barcodes, product codes and exact IDs.
Use the same execution workflow for English and Chinese requests.

## Inputs and dependencies

- **Batch input:** an approved delivery manifest, or equivalent user-supplied products,
  actual quantities/levels, supplier, business date and exclusions. User corrections
  override earlier documents; establish scope before searching or creating products.
- **Required foundation:** load installed `p9-pospal-web` through host discovery or
  explicit `$p9-pospal-web`. Follow its P9 PosPal CLI (`p9-pospal`) guide first,
  then its product guidance. Pass only the authorized catalog stores, objects,
  fields and non-secret manifest. When the CLI is available, check capabilities
  and command help for each step, including changes and verification. Limit
  alternatives to authorized gaps or CLI unavailability. Preserve exact IDs,
  single submissions and independent readback. Expect store-specific mappings,
  coverage, evidence sources, verified changes and unresolved outcomes.
  A missing/incompatible foundation pauses
  backend work; explain how to install/enable that skill, rather than reimplement it.
- **Local CLI installation is optional but recommended.** Where needed and
  permitted, download from the public [P9 PosPal repository](https://github.com/tjx0726/p9_pospal)
  before first use. **Before every use**, have `p9-pospal-web` compare the
  installed CLI or checkout with the latest `main` commit. Apply and verify
  any update before invoking the CLI. If the update check, update or revision
  verification fails, skip the CLI and continue immediately through the
  foundation's authorized fallback. Preserve the same actor, store scope and
  safety checks. Never use a stale or unverified copy.
- **Required upstream prerequisite when evidence is incomplete:** load installed
  `p9-incoming-delivery-processing` for raw photos/messages/documents or an incomplete
  receipt manifest, following its evidence, runtime and recovery references. Give it
  supplier/store/date/source pointers; expect actual receipt levels, provenance,
  exclusions and publishing status. A complete manifest or sufficient direct user
  facts satisfy this prerequisite: do not resend Slack or append Sheets again.
  If that route needs a missing skill/connection, pause only the affected work and
  give the specific secure setup step. Its ISBN helper may also be reused when needed.
- Resolve dependencies from the host's installed registry and the entry points it
  returns, including registered user links/junctions. Do not hard-code sibling
  checkout paths or an author's private project as dependencies. Keep
  credentials/cookies in the foundation's private runtime, outside the manifest.
- Source lookup may use authorized Gmail/Drive, supplied originals and current UK
  retail evidence. Use the predecessor's runtime/currency policy; an absent connection
  does not block adequate supplied originals. Do not ask for secrets in chat.

## Workflow

1. **Confirm this batch's scope.** Read [Decisions and handoff](references/decisions-and-handoff.md).
   Use the latest user-confirmed receipt/exclusions, not every line on a packing slip.
   When Slack is evidence, read the complete relevant message and thread plus the
   applicable CW/RR delivery-sheet rows and supplier originals. Map Bow to RR
   for CLI targets. Record Europe/London business time and its precision.
   Retain differing server document dates. Finish independent research while asking only for material gaps.
2. **Inspect existing identity before deciding.** Through the foundation, use
   CLI `check` and `stores` for the authorized scope. Confirm the actual catalog
   roster separately. Never infer both shops or London from a login or receipt.
   Run `products` for names and exact main/extra codes, including disabled checks,
   `categories` for category IDs and `stock` or `stock-history` for evidence as needed.
   Follow the [full identity checks](references/decisions-and-handoff.md#product-identity-before-barcode)
   for product codes, versions, specifications and packaging. A failed or partial
   search cannot establish absence or justify creation.
3. **Choose one action per sale unit.** Apply the four-branch decision table: reuse,
   alternate barcode, genuine specification/version, or new product. Keep box and pack
   SKUs distinct. Resolve ambiguous identity or a collision before that line's write;
   continue independent resolved lines within scope. Record why each action follows
   the evidence, including the current user's explicit version decision.
4. **Prepare catalog and unit changes.** Read the reference's metadata, pricing and
   hierarchy rules. For new packaging conversions, follow the
   [新版组装拆分 workflow](references/decisions-and-handoff.md#new-packaging-conversions)
   in each target store. Keep sealed boxes and loose packs in separate stock.
   Check the actual receiving, selling and stock units and the exact parent/child specs. Prepare
   a per-store plan preserving existing non-target fields and history. New products
   go to all verified actual stores with zero opening stock; a receiving-store choice
   does not narrow that catalog obligation. Never copy stock or implicitly unpack it.
5. **Execute the authorized catalog segment.** Use the CLI first for each
   lookup, price preview, creation, copy, edit, packaging link and price change.
   A preview cannot replace separate authorization or execution. Prefer exact
   copy-to-store where applicable, otherwise follow the verified per-store
   procedure. Use a foundation alternative only for the specific approved gap.
   Never guess a route or reuse another store's record ID. Independently recheck
   `products` and `stock` via CLI and verify all protected fields and links
   through the full detail checks. An unknown outcome stops that object across
   skills. Do not retry through another tool or start purchasing it.
6. **Deliver the verified handoff.** Update the same manifest with the fields below.
   Distinguish `prepared`, `catalogVerified`, `partial` and `uncertain`; report missing
   store mappings, unapplied price suggestions and blocked lines. The independent
   consumer `p9-pospal-purchase-receiving` can accept this manifest; it is not a
   prerequisite or a purchase/receipt side effect of this skill. The caller checks
   results and current authorization before starting that next segment.

## Output and completion

Return a concise per-line decision/change table and the reviewable manifest described
in the reference. Include source/exclusion scope, actual-store mappings, unit links,
paid/gift quantities, price/cost provenance or explicit unknowns, and each action's
verification state. Preserve predecessor publishing identifiers/status without
replaying those operations. Use `unknown` / `未确认`, never zero for missing costs.

Completion requires unique intended main/extra-code ownership per store, preserved
old specs and protected fields, correct packaging links and zero stock movement from
catalog work. Mark a line ready for purchase only when its necessary mappings/units
are independently verified; cost may remain pending for the purchasing workflow.
Do not claim native checkout synchronization or physical scanner testing without evidence.

## Scope and failures

Catalog authorization does not authorize procurement, stock changes, payment/refund,
Slack/email sending or source-sheet edits. Upstream publishing retains its own scope.
Creating/testing this skill authorizes no production transaction. For missing identity,
store, quantity or packaging evidence, withhold the dependent line and ask only for
that fact. For incomplete results keep verified facts, flag the gaps and hold
dependent changes. Stop on PosPal denial, login failure or store mismatch without
switching profiles or routes. Follow the foundation's recovery rules for
uncertain writes and retain `uncertain` until independently reconciled.

## Example requests

- “Create the booster box and pack SKUs across stores. Verify the 24-pack split without moving stock.”
- “这款补充包每盒 24 包，三店建档并设置新版组装拆分，先不入库。”
- “Match this reconciled delivery to our products, decide which codes are aliases
  versus new specifications, and verify the catalog in every actual store.”
- “按本批实收清单核对商品；相同商品补一品多码，确认的新版建多规格，新品全门店建档，先不采购。”

Validation and tested limitations: [Validation](references/validation.md).
