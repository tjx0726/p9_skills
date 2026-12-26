# Evidence, package review and validation boundaries

## P9 PosPal CLI review (2026-12-26)

Use the [CLI guide](p9-pospal-cli.md) for current routing. All earlier reviews
describe their own revisions. Their script names, login methods, timing and
route preferences do not set the current priority.

Review of the local changes on `473b7cd` against CLI `1aad6b9`, schema 1.
Codex desktop, isolated package copies and local command tests. The optional
[installation](p9-pospal-cli.md#local-installation) used a public download.
Business checks used offline synthetic inputs. The Cloud environment and branch
are the team's specified target. This review did not connect to Cloud or PosPal.

| Test | Expected and observed | Verdict |
| --- | --- | --- |
| `capabilities`, command help and synthetic runs | All 31 advertised commands accepted their demo cases. This version advertised 30 web reads including two price previews and a synthetic `prices simulate` command. | Pass |
| Optional public installation | Installed `tjx0726/p9_pospal` from `main` into a fresh Python 3.15 virtual environment without GitHub sign-in. Verified revision `1aad6b9`, `p9-pospal capabilities` and an RR-only `products --demo` alias lookup outside the checkout. | Pass |
| Entry point and CLI guide checkout examples | All 25 command lines ran. The 19 web templates were exercised only after substituting `--demo` and synthetic inputs. The one-store native job used only its matching assignment and seed. | Pass |
| `000-ALIAS` and `000-BOX`, RR and CW | Main/alternate codes resolve to a common string UID with distinct local IDs. Stock flags are separate from product-only results. Purchase, flow, movement and history references matched in the synthetic CW sample. | Pass |
| RR retail impact and two-store native plan | Checked the requested record scopes and `applied:false`. Two stores and three selected tiers produced eight planned fields. Simulation stayed synthetic. | Pass |
| `sales ranking --demo --store RR --page-size 1 --max-pages 1` and mixed London/RR `status` | Exit 2 with incomplete pagination or a per-store profile error. No rank for a truncated result. The mixed response retained London and flagged RR. | Pass |
| Missing or duplicate store, wrong profile, cross-store or disabled ID lookup, unscoped identification, absent enabled SKU and wrong job scope | Eight exit-1 failures on stderr. No account or transport retry. | Pass |
| Isolated bundled suites and eight help screens | 104 Python tests passed on each of 3.11.17, 3.12.16, 3.14.9 and 3.15.0. Node.js 26.8.2 passed 79 tests including shared fixtures. All eight help screens direct every operation to `p9-pospal` first. | Pass |

### Update check before every use

Tested the [update procedure](p9-pospal-cli.md#check-for-updates-before-every-use)
in temporary environments using the public repository and synthetic CLI inputs.
The fresh pip installation at `1aad6b9` was reused without reinstallation.
Both an older pip installation and a clean local `main` checkout advanced from
`260e848` to `1aad6b9`. Both revisions reported package version `0.2.0`.
Compared each revision with public `main` before `capabilities`, `products --help`
and an RR-only `products --demo` lookup. All passed. Managed Cloud refresh and
live access remain untested.

### Continuing after update failures

The three skill entry points, CLI guide and eight helper help screens were
checked for consistent fallback guidance. The following isolated checks used
mock services and invoked the documented alternatives directly.

- **Update check timeout (P9).** The product helper matched the exact RR record
  using the London actor. No second store, browser visit or change was needed.
- **Upgrade failure (R10).** Read-only `purchase.inspect` on an already received
  CW order showed two paid units, one gift and zero outstanding. The mock ledger
  and stock agreed. No receipt was resubmitted.
- **Boundaries.** P7 and R8 still prohibit another route after an incomplete
  PosPal search or access refusal. Host selection of the fallback, Cloud refresh
  and real PosPal access remain unverified.

### Capability changes

Static routing review only. For an authorized change newly supported by the
installed CLI, use that command even when a helper exists. If it supports only
the preview, keep the preview on the CLI and limit the authorized fallback to
the missing action. Recheck via the CLI first. Denial, a partial result or an
uncertain submission blocks dependent work. No hypothetical commands were run.

### Review checklist

- [x] **Metadata and bilingual discovery text.** Matching names, valid descriptions,
  English and Chinese examples and distinct business responsibilities.
- [x] **Instruction clarity and workflow.** Scope, CLI selection, command checks,
  partial results, authorized gaps and once-only mutation recovery are explicit.
- [x] **Context efficiency.** The entry point links to one CLI guide and separate
  business references. Reports do not require legacy login instructions.
- [x] **Output, verification and errors.** Reviewed per-store and preview schemas,
  string IDs, missing values, partial coverage, authorization and hold conditions.
- [x] **Dependencies and package boundaries.** Internal links resolve in isolated
  packages. Callers use the installed foundation. The external CLI remains separate.
- [x] **Runtime, setup and security.** Declared trusted setup and missing-access
  flow. Synthetic bundled tests cover precedence, denial and changed store identity.
  No production data, credentials, session transfer or live operations were needed.
- [x] **Reusable scripts and documentation.** Retained both implementations and
  existing job formats. Help text, references, catalog and team routing agree.
  Callers check current CLI capabilities for each step. Helper flags apply
  only to approved gaps. Keep the private journal across recovery.
- [ ] **Host selection, output language, weak-model and cross-model tests.**
  Not run in fresh sessions. No claim about automatic discovery, language overrides,
  minimum runtimes, other platforms, live permissions, writes, checkout, or Pixie/Dot
  dispatch and return.

## Evidence vocabulary

- **Historical executed:** a dated prior operation had independent record readback.
  This does not establish the current session, role, configuration or deployment.
- **Inspected:** a form/page/static handler or source was read. No business write is
  implied. Inspection of a control does not prove its execution permission.
- **Official documented:** a linked PosPal instruction describes the general workflow.
  Recheck the current tenant; this package did not exercise that branch merely by reading it.
- **Template / unverified:** an operational procedure still needs the live page,
  authorized task and independent result before being called successful.

Do not collapse these levels into “tested”. Upgrade evidence only after an actual
authorized run, and describe the result without secrets, real account values, member
records, cookies, browser endpoints or historical production payloads.

## Live transfer, timing and batch review (2026-12-19)

- [x] **Metadata, bilingual discovery, instructions and workflow.** The entry
  point and catalog cover shop and head-office scope, status, price and stock
  checks, London-time scheduling and separate transfer stages. The detailed
  [job guide](operations.md) links the [transfer form](stock-flow.md#two-store-transfer)
  with synthetic values. Examples separate authorizations and preserve exact IDs.
- [x] **Context, output and verification.** Keep task-language answers and
  explicit inventory, time and status fields. A dedicated test product was
  created, renamed and given an alternate barcode, then copied to both stores.
  Checked prices, member tiers and promotion scope. Two exact codes resolved to
  one SKU per store. The transfer created, dispatched and received one unit
  through London alone, with separate IDs, stock deltas and ledger entries.
  No branch login was made for those steps.
- [x] **Live write boundaries.** A dedicated test supplier and zero-cost test
  order covered automatic approval, a partial receipt and final receipt with
  a gift. A synthetic member was created, initialized, read, edited and
  retired after an independent history and rights review. Verified the
  immediate price change, the future rule's native time and pending state,
  and later execution with matching live retail and tier prices. An observed
  delay of about ten minutes on this test is not a fixed scheduling interval.
  Supplier binding, mode setup, editing one Games interest and cleanup used
  scoped test adapters. They are outside the general job interface.
- [x] **Security, configuration and errors.** Existing owner settings and
  private store mapping remain in use. Workers receive separate read-only
  connections. Sessions stay in memory. Tests cover missing stores, disabled
  matches, interrupted replies, conflicting UIDs, clock drift, London DST gaps
  and folds, rollover and single-use journals. No credentials, real business
  inputs, member data or request captures ship in this package.
- [x] **Dependencies, setup, scripts and package boundaries.** No new
  package or sibling dependency. Python uses system zone data for
  Europe/London and Asia/Shanghai. Existing Node modules remain available.
  Isolated Python 3.11 and 3.15 runs passed 104 tests each. Node 26 passed
  79 tests. Checked skill metadata, local links, JSON and synthetic examples.
- [x] **Timing and reproducibility.** Separate process startup and login from
  warm reads. Compare medians for repeated queries, and count a successful
  workflow separately from recovery. Three alternating read trials on one
  test product checked stock, prices, dual-status lookup and pre-receipt
  reads. Later refinements to product verification and receipt preparation
  were timed as reads, without generating additional live documents.
- [ ] **Weak-model, discovery and language matrix.** Guidance and examples
  were reviewed in both languages. No independent model or automatic
  discovery run, minimum Python 3.10 runtime or other OS was tested. Manual
  approval on a pending live order, combined workflows, checkout, label
  printing and physical scans remain unverified. Earlier reviews below
  describe the narrower evidence available at each date.

## Price and discount review (2026-12-19)

- [x] **Metadata, language and routing.** Updated English and Chinese discovery
  terms, examples and the catalog. The [price check](product-query.md#price-and-discount-checks)
  covered promotions and membership terms by default in the bundled Python helper.
  Product-only callers keep their documented interface. Node retains the base
  product schema. Report retail first and distinguish customer eligibility,
  bundle prices and estimates in the user's language.
- [x] **Workflow, efficiency and error handling.** One London owner login
  supports parallel authorized store reads and distinct promotion details.
  Independently verify each store, record, assignment and current schedule.
  Partial promotion coverage preserves the verified retail record and exits
  with code 2. The stock-only path skips the extra requests.
- [x] **Security, runtime and dependencies.** Standard library with London
  time zone data. Reuse the configured store map and isolated in-memory
  sessions. Pricing workers use four read-only routes. No checkout, saved
  authentication state, individual customer data or sibling skill dependency.
- [x] **Bounded live verification.** Both shops returned two matching SKUs.
  The active-list requests returned 11 and 14 non-expired offers, with 14
  distinct detail IDs across the two lists. Confirmed a matching grade-only
  percentage rule and payment condition separately from the matching
  pre-promotion retail amounts across seven enabled grades. Checked fixed price,
  stepped discount, category exclusion, product tag and bundle structures.
  No promotion was edited and no sale was simulated in the live system.
- [x] **Package and regression checks.** Isolated Python 3.11 and 3.15 runs
  passed 92 tests each. Node 26 passed 79 tests including common record
  parity. Metadata validation and local link checks passed. Synthetic tests
  cover exact UIDs, grade privacy, store scopes, eligibility, thresholds,
  excluded categories, time, incomplete reads and single-login reuse. Grade
  tests include rates of 100%, general fallback, restricted sales and partial
  coverage without discarding other verified prices or promotions.
- [ ] **Remaining coverage.** Second-item and spend-threshold branches are
  form-derived and tested offline. Unsupported schedules or rule types remain
  partial. Individual vouchers, native checkout and stacking outcomes were
  not verified. Other operating systems, minimum Python 3.10, a second model
  family and automatic discovery were not tested.

## Operations runner review (2026-12-19)

- [x] **Metadata correctness, Chinese and English discovery, instruction clarity.**
  Updated the bilingual entry point, domain references and catalog. The
  [operations reference](operations.md) separates authorized stages, shows
  private JSON examples, documents inputs and outputs and links existing helpers.
  Requests for automation do not trigger transactions.
- [x] **Workflow determinism, weak-model guidance and context efficiency.**
  Choose a single supported action with explicit scope and identifiers.
  Reuse the London owner for reads and bind each write actor. Product readers
  have no mutation route. Existing immediate pricing and variant workflows
  remain separate. No new sibling skill or third-party dependency is required.
- [x] **Output language, verification and errors.** Use the request language.
  A preview is read-only. Each mutation has independent readback and an
  exclusive operation journal. Unresolved stages block replay. The reference
  covers privacy, outages, partial progress, uncertain replies and recovery.
- [x] **Runtime configuration, setup, security and package boundaries.**
  Python standard library with London time zone data, private store map,
  existing owner credentials and memory-only sessions. No personal records,
  login values or captured production payloads in fixtures. Test command from
  the skill root is `python3 -B -m unittest discover -s tests -p 'test_*.py'`.
  Existing Node tests use `node --test tests/*.test.cjs`.
- [x] **Reusable scripts and documentation.** Isolated macOS checks passed
  on Python 3.11 and 3.15 with 76 tests on each, including 24 new offline tests.
  Node 26 passed 79 tests. Skill metadata, local links and JSON were checked.
  An independent offline forward test exercised a partial paid/gift receipt
  and a destination receipt, including lost responses and replay attempts.
  Added regression checks for inconsistent open counts, inverted movement
  quantities and document-number drift on both sides of a transfer.
- [x] **Bounded live reads.** Used the current authenticated selector,
  product, purchase, stock-flow, movement and pricing contracts. Checked
  previews for ordinary creation/edit, transfer submission, future pricing,
  purchase creation and direct receipt. Reopened waiting, partial and completed
  orders and both records of a transfer. Read the member category and Games
  schema and preflighted a synthetic absent member number. No existing
  member profile was opened. A separate timed run reused one London login
  for the three-scope barcode check and purchase/configuration reads.
- [ ] **Original preflight limits.** This earlier preflight did not submit
  writes. See the dated batch review above for later live evidence.
  Simulations establish request and verification logic,
  not live acceptance, permissions, timing or future execution. Staged receiving,
  combined transfers, conversion or warehouse branches, financial or entitlement
  actions and native checkout are outside this runner. No independent automatic
  discovery, different model family, minimum Python 3.10 or other OS matrix run.

## London shared-login review (2026-12-19)

- [x] **Scope and instructions.** P9 identified London as the shared read
  account for the head office and both shops. The entry point, access rules,
  product reference and catalog distinguish the login from requested stores.
  Python maps with `sharedLogin` use one login. Older maps and single-store
  clients remain compatible. No additional dependencies or changes to writes.
- [x] **Bounded live check.** London's authenticated parent ID and account
  matched the selector and the independent settings check. One Python login
  returned two products in each of the three requested scopes. Store-bound
  details agreed with earlier branch reads, including differing quantities
  for the same barcode. Other modules were not audited in this test.
- [x] **Security, setup, failures and isolation.** On macOS, Python 3.15.0
  passed 52 tests and Node 26.8.2 passed 79. All 18 Python lookup tests also
  passed on 3.11.17. Synthetic requests verified one parent login, a single
  branch, hidden targets, mismatched details, rejected login, wrong parent,
  scope drift and cookie cleanup. Skill metadata and 71 local links passed.
- [ ] **Host coverage.** The prior discovery, language and model limitations
  below remain. No new cross-model, employee or checkout claim.

## Stock and price query review (2026-12-19)

Tested on Codex Desktop for macOS, Python 3.15.0 and Node 26.8.2. The revision
adds stock, unit and stock flags to product rows. Existing selectors and the
single-store response envelope are unchanged. Strict consumers should accept
the extra fields. The optional store map and parallel CLI are Python-only.

- [x] **Metadata, package and catalog.** The isolated skill passed metadata
  validation and 71 local links including anchors. No new skill or package
  dependency. Both implementations use standard libraries.
- [x] **Instructions, scope and context.** A configured owner lookup starts
  from the entry point. Setup and existing-session details are in
  [Product query](product-query.md). Store-specific credentials and the
  independently verified store map stay outside the package.
- [x] **Runtime setup, security and failures.** Synthetic tests cover source
  precedence, denied access, invalid maps, switched stores, a wrong second
  detail, concurrent independent lookups, one failed branch, partial pages,
  connection cleanup, proxy selection and bounded compressed responses.
- [x] **Results and reusable scripts.** Isolated suites passed 45 Python and
  79 Node tests, including 24 shared query cases. The 11 Python lookup tests
  also passed on Python 3.11.17. An 11-SKU two-page search used two store
  checks and 11 exact detail reads. An ID batch used one store check.
  Returned prices and quantities were read afresh.
- [x] **Live verification.** A bounded Python keyword lookup for two variants
  at two stores matched the prior names, barcodes, retail prices and stock
  from the live detail responses. Python exact barcode lookups at both stores
  and a Node exact barcode lookup at one store agreed. Both single non-parent
  selectors matched the authenticated account and independently
  checked settings ID. The keyword run went from 15 to 9 requests per branch,
  including login, with no dashboard or settings requests on the new path.
  No write or persistent login was performed.
- [x] **Chinese forward test.** An independent Codex run used the entry point
  and a synthetic CLI transport. For “查银豹，Moon Gate 在 CW 和 RR 各有多少盒、
  零售价是多少？同名商品分开列，给我条码”, the answer preserved two distinct
  leading-zero barcodes and correctly separated zero from unknown inventory.
- [ ] **Discovery, language and model coverage.** Bilingual metadata and examples
  were reviewed. Fresh automatic selection, boundary prompts, English replies,
  overrides, weaker models and cross-model coverage were not tested. No new
  compatibility claim. Live employee, proxy, checkout, minimum runtimes
  and non-macOS environments were not tested for this revision.

## Product query revision (2026-11-29)

That revision added the Python `query_products.py` helper and
retained `query-products.cjs`, composing `access.cjs` and `direct.cjs`. Task-specific
paths, accounts and original payloads were removed while generalising the earlier
query procedure. Both standard-library transports are restricted to login and
product/store reads. Name
search reads complete pages without merging specifications; exact barcode mode
filters main/alternate codes after independent detail reads. Results use `sellPrice`,
retain missing/zero values and report incomplete coverage. Named `pospal_<block>_*`
credential aliases preserve existing source precedence and block identity.

The owner landing sequence now permits three bounded, same-origin GET redirects
among the observed `/Home`, `/Dashboard` and `/Dashboard/Retail` paths. Business
requests still reject redirects; no password or business operation is replayed.
The visible-store selector's URL-encoded POST contract was separately observed;
its returned visibility is not an organization roster.

Validation host: Codex desktop on macOS, Python **3.15.0**, Node.js **v26.8.2**,
2026-11-29. Desktop
build/model identifiers were not exposed for this review. The offline suite uses
synthetic data with no external network. A bounded authorized live run of the new
Node CLI verified owner authentication, store binding, keyword search, independent
detail/UID readback and exact alternate-barcode filtering. The Python CLI separately
verified an exact alternate-barcode query on the same authorized tenant. No production credential,
store/product identifier, price, raw response or session state is retained here.
Live multi-page, disabled-record, employee and checkout behaviour were not tested.
The newly documented minimum runtimes (Python 3.10 and Node 24) were not separately
run for this change; the actual tested versions are recorded above.

See the current review below. Older records retain their original dates and scope.

## Historical direct API revision (2026-11-27)

That revision prioritized a verified business API, followed by configured
lightweight headless and Tabbit control. The [CLI guide](p9-pospal-cli.md)
supersedes that order. Request-only clients needed no browser process.
Standalone employee HTTP login was unverified for that adapter. No Tabbit
startup, production login retry or historical write replay was performed.

`direct.cjs` adds a runnable ordinary product read and complete Games
read/prepare/single-save/independent-readback flow. It composes the existing access
and Games helpers. The new fixture uses the stored definition and hidden-input archive
structures, with synthetic IDs/data only. Existing callers/credential formats remain
available; callers can now select the API route without opening an editor. The only
additional helper transport prerequisite is an available APIRequestContext or
Playwright request factory; no browser executable or persisted cookies are required.

## Provenance and coverage

The authoring input was the user's local PosPal analysis reports and product-workflow
references. The package includes the necessary generalized facts; those original files
and their absolute machine paths are not runtime dependencies. Historical scripts,
orders, IDs, account files, member rows and raw captures were not bundled.

| Capability | Source and established boundary |
| --- | --- |
| Public owner/employee login forms | `web-login-ui-20261127/visible-fields.json`: Playwright/Chrome inspection switched both modes and observed their input placeholders, including the shared password control. No employee login submission was made. |
| Current owner authentication | `web-login-ui-20261127/owner-readback.json`: the separate browser session's owner login submission did **not** yield an authenticated session (`authenticated=false`, `storeVerified=false`, `memberProfileRead=false`). The cause was not established. No other identity was tried; no live member/store state was verified afterward. |
| Historical owner login and store-scoped reads | `网页后台无浏览器访问与核对.md`: earlier owner logins and bounded reads, including the historical beta43 deployment. Those are not a successful 2026-11-27 login. Employee credential success remains unverified. |
| Independent HTTP query coverage | 2026-09-23 recorded 52 queries/51 business successes; 2026-09-24 recorded 20/19 across three accounts, one store-invisible result and 6/6 matching summary comparisons. This establishes tested contracts/scopes, not unlimited access, a global roster or current authentication. |
| Store detail versus visible chain list | The same historical read-only guide identifies `/Setting/Info` and `/Account/LoadSubStoresWithGradeDDLJson` with the selector's `withParent` option. A dropdown establishes its returned visibility only, not organization completeness or edit rights. |
| Browser availability | The independent 2026-11-27 probe found Tabbit's `CLI_REGISTRATION_UNAVAILABLE`; the Playwright route could inspect the public form. This is a tool-availability observation, not a permission bypass or proof of authenticated access. |
| Product read/edit/create, extra barcodes and multi-spec saves | `商品数据与计价.md` (including 2026-11-20/22/27) and the product workflow's `backend-contracts.md` / `isbn.md`: direct HTTP summary/list/detail and SaveProduct(form productJson), SaveProducts, alternate-barcode and multi-spec/1:36 relation saves with independent lookup. Reuse their applicable projections first; current metadata and units still govern. |
| Packaging strategies | `商品数据与计价.md`, 2026-10-11: traditional pack configuration and unpack/assembly had historical stock/readback evidence; minimum-unit virtual stock was inspected in source/configuration, not validated by those traditional tests. Native sales/refunds in the report do not authorize native work here. |
| Purchases and linked direct receipt | Product workflow `purchase.md` / `backend-contracts.md` and product report: direct HTTP CreateProductPurchase and ProductPurchase/CreateStockFlowIn with purchase, stock-flow lines and fresh-stock readback. Some batches auto-approved; independent AuditProductPurchase was source-mapped, not tested by that success. Unknown staged/warehouse/quality branches need their actual contract. Derived DTO totals were not sole evidence. |
| Independent inbound | Official [inbound guide](https://blog.pospal.cn/kb/2129): documented pending versus completed receipt, prepayment and supplier-update options. No independent inbound was executed to author this package. |
| Two-ended transfer | Historical browser captures were followed by a direct HTTP trial on 2026-12-19. London completed all three CW to RR stages, verified against both documents, stocks and ledgers. See [stock flow](stock-flow.md#two-store-transfer). Combined branches still require separate verification. |
| Member base/private fields and Games | `会员功能调用链.md`, 2026-10-10 sections on structured titles, capacity/text limits and cross-store initialization: title JSON, actual owner/key binding, JSON save and independent complete readback. Confirmed P9 new-member default explicitly initializes all zero when no interests are specified; it is not a universal tenant default. |
| Separate member experiments and limits | The 2026-10-09/10 sequence tested remarks, base/private values, shared field count, Games and title metadata separately. UI limits were remarks 128, values 20, title 10; web API English/common Chinese 255 complete, 256 truncated despite success. The 255-Chinese value was 765 bytes; emoji/combining boundaries remain unknown. Basic/private share 30 definitions. The 76-character test/restoration, later three-store/202-member zero initialization and in-place 237-character title change were separate historical experiments, never a default bulk action. |
| Member single deletion | Official [member guide](https://blog.pospal.cn/kb/1177) documents the edit/trash route and no bulk deletion. No current-tenant deletion was tested here. |
| Price schedule | Product report/frozen mapping 2026-10-11 established editor/scheduled-Save observations only. On 2026-11-29, one authorized immediate retail/existing-member-tier Save→readback→Batch flow was executed and verified for two assigned stores; the unassigned operation-store copies and protected fields were checked. See [Price schedule](price-schedule.md) for the exact bounded contract. The 2026-12-19 live review also verified one London-time scheduled change through execution. Cost, label, automatic-discount branches and native checkout remain unverified. Official [price guide](https://blog.pospal.cn/kb/2479) is general guidance. |
| Discount, stepped and package promotions | Official [discount guide](https://blog.pospal.cn/kb/2195), [stepped guide](https://blog.pospal.cn/kb/28774) and [package guide](https://blog.pospal.cn/kb/28778): documented menus/conditions, not tenant-specific save or checkout verification. |
| Owned coupons | `优惠券核销与有效期.md`: historical bounded rule/instance behavior; official [coupon guide](https://blog.pospal.cn/kb/2082) supplies web navigation. Single-instance expiry extension was not proven; fixed-rule changes must not be generalized to relative validity. |
| Independent count cards | Official [count-card guide](https://blog.pospal.cn/kb/109): definitions and web detail routes; current-role purchase/redemption controls are unverified. No course/third-party API prerequisite is imposed. |
| Other modules | Discovery procedure only. Determine visibility/read/write status in the actual role without submitting arbitrary tests. |

Official pages above were opened on 2026-11-27. They contain both older and newer
navigation; use the page version actually available. Backend verification does not
certify native display, checkout pricing, synchronization, accounting or a new role.

## Local verification record (2026-11-27)

Authoring date: 2026-11-27. Target: locally discoverable Codex skill on this Windows
host. Independent discovery used **Codex 0.169.0-alpha.11.1**; the authoring desktop/model
build was not recorded. No cross-model or weakest-model compatibility claim is made.
Helper verification used Node.js **v24.22.3** and fake
data only, without business/network calls.

Run from the installed/copied skill root:

```text
node --test tests/access.test.cjs tests/games.test.cjs tests/direct.test.cjs
```

| Check | Result / scope |
| --- | --- |
| Games exact serialization and 2,048 one-bit transitions | **Pass**: all 256 bit combinations, each of eight single-interest changes, preserve the other bits and 76-character format. |
| Games malformed/unset/zero handling | **Pass**: missing, duplicate, reordered, truncated, unknown and invalid values fail; unset needs explicit initialization. |
| Definition binding and schema drift | **Pass**: actual synthetic UID/key/owner and complete title are preserved; changed type/length/pattern or non-text definition cannot produce a save row. |
| 64-bit IDs | **Pass**: raw numeric JSON IDs remain exact strings; an already rounded ID is rejected. No claim of repairing previously rounded data. |
| Private access helper | **Pass**: fake owner/staff, BOM, first `=` / `:` / `：`, quoted delimiters, leading zeros, named blocks, unique unsectioned legacy format, runtime/binding/local priority, placeholder/duplicate/conflict/denial handling and exclusive template creation. |
| Form fill and origin checks | **Pass with fake pages** in the local tests: correct mode/password meaning, no submission, and rejection before any fill for a wrong origin or a redirect after mode selection. Independent acceptance additionally reported actual Playwright/Chrome filling of both modes on fake pages with all external traffic blocked, leading-zero preservation, wrong-origin fields remaining empty and zero submissions. Neither is a live authentication test. |
| Direct request pipeline | **Pass in synthetic tests**: owner bootstrap, memory-only context, Setting/Info, exact product ID/store, Games current definition/owner/schema, conflict re-read, single JSON save and independent two-group/profile readback. Sparse historical profiles map missing optional fields to null without fake dates; exact null→Gregorian-0 flag normalization is reported separately and needs only that specific scope. |
| Response/limit negatives | **Pass in synthetic tests**: repeated form keys versus JSON-string fields, bare arrays, JSON/HTML envelopes, raw 64-bit IDs, 20/21/128/255/256 English/common-Chinese archive boundaries, value/title JSON 255/256 distinction, success with a 20-character truncated value, private/title/birthday side effects and uncertain write replies. No automatic write replay or UI retry. |
| Independent transport acceptance | Reported **Pass** using real Playwright APIRequestContext against a TLS mock listening only on 127.0.0.1, with no browser and zero PosPal online requests: owner login/cookies, store confirmation, product read, full Games readback, no-op suppression and successful-response truncation detection. Two distinct changes produced exactly two writes with no replay. This is not current production authentication. |
| Helper test total | **29 passed**, zero failed, from source, isolated temporary copy and global installation; includes the prior 15-test access/Games baseline and 14 direct-flow tests. |
| Skill Creator metadata validator | **Pass** on the isolated revision. Validator-only PyYAML is in the temporary review directory and Python UTF-8 mode is used; neither is a skill runtime dependency. |
| Isolated copy and local links | **Pass**: the 16-file package has 21 resolving internal links/anchors and 11 placeholder-only configuration entries; isolated tests require no source checkout or local analysis report. |
| Global installed/source equality | **Pass**: all 16 source, installed and isolated files match by per-file SHA-256. The updated installed entry also passes Skill Creator validation. The installation follows the existing user-level `.agents/skills` convention; the prior installed package was retained privately for recovery. |
| User-level discovery | **Pass, independently verified**: a fresh Codex 0.169.0-alpha.11.1 app-server outside this repository returned `p9-pospal-web` from `skills/list`, with `enabled=true` and `scope=user`. This confirms registration/discovery, not natural-language automatic selection or a completed business task. |

## P9 review checklist and release gaps (2026-11-27)

| Checklist area | Review result |
| --- | --- |
| Metadata, bilingual description/examples and scope | Defined in `SKILL.md`; final parser/link verification recorded above. Web-only scope is separate from native checkout and supplier-specific delivery policy. |
| Clear inputs, ordered workflow, output and failures | Static review: store/role, relevant reference, scoped change, once-only execution and independent readback are explicit. Unknown results stop replay; missing setup uses private routes. |
| Context efficiency and dependencies | Entry point routes to the needed domain and shared direct/access references. Request-only execution precedes lightweight headless, then Tabbit. No required sibling package or local report path; Node helpers use an injected request context/factory. |
| Runtime settings and setup | Declared names, runtime/binding/local order and private template are documented; synthetic helper tests pass. Live secret-manager/browser bindings remain unverified. |
| Security and permissions | No working credentials, member records or browser state are packaged. Current user/test authorization and linked non-test/financial scope are distinct. Requested member query/export remains available through the approved private destination. |
| Package boundary and catalog | Self-contained top-level folder; README catalog entry added. Verify the isolated copy and installed equality above before handoff. |
| New scripts and fixtures | Pure Games/access helpers plus the direct workflow use synthetic fixtures shaped from stored definitions/archive inputs. No historical executable business script, real ID/account/member row or cookie was imported. |
| Output language and instruction behavior | Rules and bilingual examples exist. Fresh-session English/Chinese behavior and explicit output-language overrides are **Not run**. |
| Discovery and model coverage | Fresh-session automatic/explicit skill selection, negative native-only prompts, the least-capable model and a second model family are **Not run**. Do not claim those configurations passed. |
| Live workflows | Current authenticated identity, member write, receipt/transfer, price/promotion/coupon/card writes are **Unverified** in this authoring task. The unsuccessful owner-login probe is preserved above. |

Fresh-session acceptance should use equivalent English/Chinese requests: a read-only
store capability check, a specified alternate-barcode edit, an existing unset member
versus a newly created P9 member's Games initialization, a schema-drift rejection,
missing/denied setup, an uncertain receipt result and a native-only near match. Use
fake artifacts/read-only access or isolated authorized tests, record the actual host,
model, prompt, selected resources and outcome, and never fabricate a pass to fill a matrix.

## Reconciliation with related skills

The existing supplier-specific product workflow contributed generic identity,
projection, alternate-barcode, purchase-unit and uncertain-outcome facts. This package
adds a general web entry point, employee-mode form handling, private access parsing,
Games logic and broader marketing routes. It intentionally does not carry that
workflow's automatic three-store updates, brand/MSRP/tax defaults, local report writes
or native-input adapters: those depend on a different task's authorization and inputs.

## P9 product-query change review (2026-11-29)

No breaking input/invocation change or credential-file migration is required.
Changed resources: the skill entry point and catalog; access/direct helpers and
their regression fixtures; the new product-query CLI/test/reference; the access,
direct, products and evidence references; and placeholder-only settings comments.

| Verification | Result |
| --- | --- |
| Source and isolated skill-folder regression suites | **Pass: 43 Node tests and 6 Python tests**, zero failures. Includes existing Games flows and 13 shared product-query scenarios. |
| Shared implementation fixtures | **Pass: 13 scenarios** produce matching Python/Node query results and business error codes, including full/limited paging, exact main/alias barcodes, zero/missing prices, changed identities and rejected logins. CLI parser codes differ as documented. |
| Standalone CLI help and sanitised invalid-argument/missing-setup output | **Pass** in the executable suite. |
| Skill Creator metadata validation | **Pass** on the isolated package. |
| Internal Markdown paths/anchors | **Pass: 28 links**, all within the isolated package. |
| Credential/production-data scan | **Pass** for this change and the distributable package; no working values, local project paths or production identifiers added. |
| Live owner keyword/alternate-barcode query | **Pass**, bounded read-only Node keyword/alias and Python alias CLI runs; live values are not packaged. |
| Fresh-model discovery/language matrix, live multi-page/disabled/employee/checkout | **Not run**; no compatibility/completion claim for these cases. |

- [x] **Metadata correctness.** Existing `p9-pospal-web` name/folder preserved;
  bilingual discovery description updated. Metadata validation recorded at handoff.
- [x] **Chinese and English discovery.** Static discovery terms and equivalent
  request examples cover store product prices. Fresh-session automatic selection is
  **Not run**, and no new automatic-discovery compatibility claim is made.
- [x] **Instruction clarity.** Three selectors, one-store scope, setup, current
  price field, output fields, exit codes and missing/partial states are defined.
- [x] **Workflow determinism.** Summary → complete pages → identity/detail reads;
  changes, denied access and response drift fail without a business write/replay.
- [ ] **Weak-model compatibility.** **Not run**; no lowest-model claim is made.
- [x] **Context efficiency.** The entry point routes to the single query reference;
  the script removes repeated ad hoc login/search code and needs no sibling skill.
- [ ] **Output language behaviour.** Shared English/Chinese rules remain in the
  entry point; fresh-session defaults and language overrides are **Not run**.
- [x] **Output and verification.** Exact record/store/UID binding, barcode filtering,
  full-page counts, missing/zero price and partial coverage have executable checks.
- [x] **Error handling.** Synthetic cases cover malformed selectors, repeated/missing
  rows, changing totals, wrong identity, rejected/foreign redirects, transport failure
  and oversized bodies. Missing setup/CLI errors do not log raw exception details.
- [x] **Skill dependencies.** This is the existing PosPal foundation; access and
  business contracts are reused internally, with no new skill dependency or cycle.
- [x] **Runtime configuration.** Synthetic alias, source-order, duplicate/conflict,
  multi-store ambiguity and denial checks pass; live local named blocks were used
  without printing credentials. A live secure-manager connection is **Unverified**.
- [x] **Setup guidance.** Private setup/reconnect instructions remain authoritative;
  CLI inputs contain no passwords and an existing staff session can be injected.
- [x] **Security.** The native transport enforces read-route/origin scope and holds
  cookies only in memory. Fixtures are synthetic; live values remain external.
- [x] **Package boundaries.** Script, helpers, tests and relative references are
  bundled in this root-level skill. Isolated-copy tests/links are checked at handoff.
- [x] **Reusable scripts.** Python is the preferred implementation, the earlier
  Node implementation is retained, and both are linked/documented with standard-library
  prerequisites and isolated shared-fixture results. Existing Node contexts and
  Python no-redirect openers have distinct adapters; CLI parser codes may differ.
- [x] **Documentation completeness.** Runtime, flags, module interface, fields,
  failure behaviour, verification command and README catalog are updated.
- [ ] **Cross-model testing.** **Not run**; no new host/model-family compatibility
  claim is made. The actual Python/Node runtimes and bounded live coverage are stated above.

Suggested regression cases include separate old/new same-name SKUs, leading-zero
alias barcodes, a zero current price with a populated RRP/cost, and a search exceeding
the configured page cap. These cases are included in the offline suite.
The repository's delivery-reconciliation skill remains separate; mail/Drive originals,
spreadsheet manifests and publishing are not required for a PosPal web task.


## P9 immediate-price-schedule change review (2026-11-29)

This additive revision preserves existing lookup invocations and outputs. It adds
Python `price_schedule.py`, retained Node `price-schedule.cjs`, shared synthetic
price fixtures, both regression suites and the price-schedule reference. It also
updates the entry-point routing, pricing/evidence references and README catalog.
The Python base form encoder now accepts repeated name/value pairs; its read-only
route allowlist is unchanged. No credential-file migration is required.

| Verification | Result / scope |
| --- | --- |
| Runtime | Python **3.15.0**, Node.js **26.8.2**. Declared minimum Python 3.10 / Node 24 versions were **Not run** separately. |
| Source and independent package-copy tests | **Pass: 49 Node and 14 Python tests**, zero failures. Existing member/access/query regression coverage remains included. |
| Shared implementations | **Pass:** 13 existing query cases plus matching price plans, decoded wire forms and seven price-execution/recovery cases. Synthetic Save/Batch counts prove no replay in those cases. |
| Python CLI | **Pass:** offline plan output, scope refusal before access/journal creation, sanitised invalid arguments and help. |
| Actual immediate business operation | **Pass:** one authorized Save, independent saved-rule verification and one Batch, followed by state/list/assignment and full product readback. Two assigned stores, four products each, retail plus three authorized member tiers: 32 requested price fields. Four unassigned operation-store records were also protected. IDs, order number and raw records remain in the private task audit, not this package. |
| Reusable functions against real DTOs | **Pass, read-only:** both implementations prepared and verified the completed task's private form/rule/product artifacts, checking 12 records including eight affected records. No new live write was issued by either reusable writer. |
| New writer transport / Node adapter | Python request encoding and exact-ID response normalization pass synthetic transport checks. The complete new Python writer and a concrete retained Node browser adapter were **Not run** against production; the authorized business flow used the independently observed same-session request contract. |
| Metadata, package links and production-data scan | **Pass** from the isolated revision; all bundled links remain internal and no credentials, production identifiers, task paths or raw business artifacts are distributed. |
| Checkout/client sync, scheduling and other write branches | **Not run**. No claim for native checkout/physical scan/labels, scheduled time zones, purchase-price changes, new member tiers or automatic all-grade discount calculation. |
| Discovery/language/model matrix | **Not run** for fresh automatic/explicit selection, bilingual output overrides, lowest-capability model or a second model family. Prior discovery evidence remains historical. |

Checklist copied from the repository authoring review, with unverified cases left
open rather than counted as passes:

- [x] **Metadata correctness.** Existing compliant name/folder/frontmatter retained;
  metadata validator passes.
- [x] **Chinese and English discovery.** Static trigger terms and equivalent
  immediate-price examples are present. Fresh automatic selection is **Not run**.
- [x] **Instruction clarity.** Operation owner versus affected stores, exact SKU/tier
  scope, supported row schema, one-price input, journal, result and runtime limits
  are explicit in the linked reference.
- [x] **Workflow determinism.** Fresh baseline → prepare/review → journal → Save
  once → saved-rule read → Batch once → rule/product verification. Uncertain saves
  and existing journals cannot replay writes.
- [ ] **Weak-model compatibility.** **Not run**; no weakest-model claim.
- [x] **Context efficiency.** Detailed price contracts and usage live in one
  conditional reference; the entry point only routes the task.
- [ ] **Output language behaviour.** English/Chinese rules and examples retained;
  fresh language defaults and explicit overrides are **Not run**.
- [x] **Output and verification.** Full-record comparisons cover requested prices
  and protected fields, including unassigned operation records and persisted timing
  rules. Backend execution remains distinct from checkout acceptance.
- [x] **Error handling.** Shared negative fixtures cover duplicate markers,
  concurrent tier prices, uncertain Save, uncertain Batch before/after execution,
  stock side effects, unsupported fields, scope drift and wrong CLI operation ID.
- [x] **Skill dependencies.** Existing PosPal foundation extended in place. Bundled
  helpers are reused; no new external skill dependency or circular import.
- [x] **Runtime configuration.** Existing runtime/binding/private-local precedence
  remains authoritative. Synthetic access tests still pass; live secret-manager
  integration remains **Unverified**.
- [x] **Setup guidance.** Credential block and expected operation ID are named;
  private setup/reconnect instructions are reused, with no secret CLI arguments.
- [x] **Security.** Synthetic distributable fixtures, explicit write routes and
  exact identity checks; journals and real task records stay outside the package.
  The list marker is documented as a duplicate check rather than a server lock.
- [x] **Package boundaries.** Required code, fixtures and references run from an
  independent top-level package copy without repository authoring files.
- [x] **Reusable scripts.** Python primary and retained Node versions are linked,
  both tested against shared fixtures. The Node adapter requirement and separate
  per-runtime journals are documented; select one implementation per operation.
- [x] **Documentation completeness.** Runtimes, usage, job schema, exits, recovery,
  capability differences, tests, catalog and current evidence limits are recorded.
- [ ] **Cross-model testing.** **Not run**; no new model-family/host claim.

Suggested improvements completed here: shared realistic recovery/side-effect cases
were added, and obsolete immediate-flow wording was replaced with the bounded
observed contract. Fresh discovery repeats remain unrun.


## P9 Normal catalogue alignment change review (2026-11-30)

This additive revision extends the existing foundation with `normal_prices.py`
(Python primary), retained `normal-prices.cjs`, one shared synthetic fixture and
both test suites. It adds the conditional Normal-audit reference and updates the
entry point, price/marketing routes and README catalog. Existing fixed-amount and
lookup inputs remain unchanged; no credential-file migration is required.

| Verification | Result / scope |
| --- | --- |
| Source and independent package-copy suites | **Pass: 61 Node and 24 Python tests**, zero failures. New Normal coverage comprises 12 Node and 10 Python tests; earlier lookup, price, Games and access coverage remains included. |
| Shared Normal behavior | **Pass:** complete normalized audit/plan output, decoded Save forms and six mutation/recovery scenarios agree across both implementations. Paging, bounded detail fallback and negative cases run in both suites. |
| Real task artifacts, read-only | **Pass:** both implementations reproduce 199 changes across 6,621 enabled/disabled store-product records, including 17 new Normal tiers; full-product checks cover all 199 affected records and the after-catalogue check finds zero remaining differences. Complete plans agree between Python and Node. Real IDs, products and orders remain outside this package. |
| Underlying business contract | The authorized 2026-11-29 operation executed four independently verified documents across three approved stores. It included unchanged zero retail, disabled records, existing and new Normal tiers, parent-owned member categories and a blocked salability flag. This is historical evidence for that bounded contract, not new permission. |
| New reusable writer | **Pass offline** against synthetic service/transport fixtures. **Not run against production** as a complete new Python CLI or a concrete host/browser adapter. Skill authoring issued no new production adjustment. |
| Runtime | Python **3.15.0**, Node.js **26.8.2** on the authoring macOS host. Minimum Python 3.10 / Node 24 and other platforms were **Not run** separately. |
| Metadata, links and isolated package | **Pass**: metadata validates; references, script imports, fixtures and both language suites run without repository authoring resources or a source-checkout path. |
| Security and production-data scan | **Pass**: no actual credentials, tenant/account/product/category/order IDs or private task paths are included in the new distributable resources. Private outputs/journals are kept outside the package. |
| Fresh model/language/discovery matrix | **Not run** for automatic or explicit selection in a fresh host session, bilingual output overrides, the weakest intended model or a second model family. No new compatibility claim is made. |
| Native and concurrent outcomes | Native checkout, label/client synchronization, live concurrent catalogue changes and other marketing/cost/scheduling branches remain **Unverified**. |

Required checklist copied from the repository review, with verification gaps open:

- [x] **Metadata correctness.** Compliant existing name/folder and metadata retained;
  description now includes catalogue-wide Normal alignment and passes validation.
- [x] **Chinese and English discovery.** Both trigger terms and equivalent request
  examples are present. Fresh-session selection is **Not run**.
- [x] **Instruction clarity.** Scope, full coverage, Normal owner/affected store
  binding, zero/disabled/fallback cases, output and failure conditions are explicit.
- [x] **Workflow determinism.** Audit → reviewable per-product plan → fresh audit and
  batch baseline → journal → Save/read/Batch → full-product check → complete rescan.
- [ ] **Weak-model compatibility.** **Not run**; no lowest-model claim.
- [x] **Context efficiency.** The entry point routes only relevant catalogue work to
  the new reference. Existing access/form/rule helpers are reused.
- [ ] **Output language behaviour.** Shared rules and bilingual examples exist;
  fresh language defaults and explicit overrides are **Not run**.
- [x] **Output and verification.** Plans expose old/new prices and counts. Full
  target records plus all supported catalogue projections are independently checked.
- [x] **Error handling.** Cases include malformed scope/date, missing fallback,
  owner mismatch, partial/repeated pages, wrong stores, denied access, plan edits,
  duplicate operation keys, uncertain writes and protected-field changes.
- [x] **Skill dependencies.** Existing PosPal foundation extended in place, with
  bundled imports and no new sibling skill or cycle.
- [x] **Runtime configuration.** Python reuses the established runtime/binding/local
  access resolver; Node borrows an authorized request context. Existing access tests
  still pass. Live secure-manager bindings remain **Unverified**.
- [x] **Setup guidance.** Named non-secret scope fields, approved owner setup and
  retained Node adapter requirements are documented; no secret is a CLI argument.
- [x] **Security.** Synthetic fixtures, lossless IDs, route/origin restrictions,
  private output guards and exclusive/atomic journals are covered. Current user
  authorization remains separate from installing or testing the skill.
- [x] **Package boundaries.** All required code and references are within the
  top-level skill and verified from its independent copy.
- [x] **Reusable scripts.** Python and retained Node versions are linked, documented
  and tested with shared fixtures; CLI/transport and journal differences are explicit.
- [x] **Documentation completeness.** Usage, runtime versions, scope schema, outputs,
  exits, recovery, evidence limits and catalog are updated; no breaking migration.
- [ ] **Cross-model testing.** **Not run**; no new host/model-family claim.

Suggested checks completed: realistic parent-owned Normal rows, retained disabled
and salability states, missing wholesale, zero retail, a pending Save under a new
journal path, and an already aligned no-op catalogue. Fresh discovery repeats remain
unrun. The test fixtures contain no copied production scripts or business records.

## Existing-group variant creation change review (2026-11-30)

This additive revision adds Python-primary `product_variants.py`, retained Node
`product-variants.cjs`, a shared synthetic fixture and both test suites. It links
the new creation/initial-pricing reference to the existing price-schedule helpers
for later retail/member changes. No invocation name, existing job schema or access
configuration is removed. The Node catalog adapter reuses the existing bounded
request transport; the audit adapter's default routes remain unchanged.

| Verification | Result / scope |
| --- | --- |
| Isolated complete package suites | **Pass: 79 Node and 40 Python tests.** New variant coverage is 18 Node and 16 Python tests, including a full Python/Node plan comparison. Existing lookup, schedule, Normal, Games and access tests remain included. |
| Shared behavior | **Pass:** zero opening stock, unchanged default/source data, explicitly selected stores and member prices, source common metadata, target cost/unit mapping, exact IDs, correct string/numeric zero membership association, individual prices, owner IDs, disabled aliases, incomplete groups, altered plans and uncertain-write read-only recovery. |
| Historical DTOs, offline only | **Pass:** both implementations accept the six captured original product projections and verify the six captured new variant records. Optional native blank fields and explicit new search abbreviations are represented. Real identifiers, products, baselines and task files remain outside the package. |
| Underlying native operation | Source creation via `SaveProducts` and selected-new-product store copies via `CopyNewProductsToStores` were executed and independently read back in the authorized bounded 2026-11-30 task. This establishes that contract's evidence; it does not authorize another task. |
| Newly packaged writers | **Pass offline** with synthetic API/transport fixtures. No new production creation, price schedule, inventory edit or disable was executed during packaging. Fresh end-to-end Python CLI login/apply and a concrete host's live Node adapter remain **Not run**. |
| Runtime tested | Python **3.15.0**, Node **26.8.2**, macOS. Minimum Python 3.10 / Node 24, other platforms and fresh host/model sessions remain **Not run**. |
| Compatibility scope | Additive code/doc update; no new cross-model, automatic discovery, language-output, native checkout or front-end synchronization claim. |

Required checklist, with untested host/model behavior left open:

- [x] **Metadata correctness.** Existing compliant name/folder retained; bilingual
  description includes multi-spec creation and validates within its length limit.
- [x] **Chinese and English discovery.** Trigger wording and equivalent requests
  are present. Fresh-session selection remains **Not run**.
- [x] **Instruction clarity.** Existing ordinary-group scope, complete source
  envelopes, store/UID binding, prices and returned verification fields are explicit.
- [x] **Workflow determinism.** Review plan → identity/source/collision checks →
  exclusive journal → one source creation and selected-store copies → independent
  source/new/group/price verification; existing journals permit reads only.
- [ ] **Weak-model compatibility.** **Not run**; no minimum-model claim.
- [x] **Context efficiency.** Conditional reference and scripts reuse existing
  access, form, journal, lossless parsing and product-row helpers.
- [ ] **Output language behaviour.** Shared language rules and bilingual examples
  remain; fresh defaults/overrides are **Not run**.
- [x] **Output and verification.** Exact new IDs/UIDs and store/barcode gaps are
  reported; source fields, inventory, member owner/bindings and group membership
  are independently checked. Checkout is a separate unverified outcome.
- [x] **Error handling.** Missing/incomplete schema, unknown tiers, wrong identity,
  disabled alias collisions, corrupt member bindings, concurrent source changes,
  changed plans and acknowledged/lost-response writes have meaningful fixtures.
- [x] **Skill dependencies.** Extended the foundation in place; all local imports
  are bundled and no sibling skill or cycle was added.
- [x] **Runtime configuration.** Python reuses the existing configured access
  resolver/session; Node reuses an authorized request channel with bounded routes.
  Existing synthetic runtime-precedence and credential tests pass.
- [x] **Setup guidance.** Runtimes, Python CLI and Node module/adapter distinction,
  private inputs, journals, owner setup and error behavior are documented.
- [x] **Security.** Synthetic packaged fixtures; production records and runtime
  scripts stay outside the package. Private journals, exact IDs, route/origin checks
  and no-replay behavior are tested. Business authorization stays task-specific.
- [x] **Package boundaries.** All required references/imports are local to the
  independently copied top-level package; no authoring-checkout path is required.
- [x] **Reusable scripts.** Python and retained Node paths, inputs/outputs,
  dependencies, commands and limits are documented and tested with shared data.
- [x] **Documentation completeness.** Entry point, product/price routes, new
  reference, evidence and README catalog are updated. No breaking migration.
- [ ] **Cross-model testing.** **Not run**; no new host/model-family claim.

Suggested regression completed: a category row with `customerUid="0"` retains its
positive category UID, an individual-customer override stays on the original, and
an incorrect binding/owner/group returned by a save can never be reported as verified.
