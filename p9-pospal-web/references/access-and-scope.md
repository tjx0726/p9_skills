# Access, identity, permissions and scope

## Execution priority and session identity

**Use P9 PosPal CLI first for every operation**, including separately authorized
changes and independent verification, even when a browser or API session is open.
[Check for updates before every use](p9-pospal-cli.md#check-for-updates-before-every-use).
If the update check, update or revision verification fails, treat the CLI as
unavailable for that step and continue immediately with the authorized options
below in order. The same order applies to other CLI unavailability and confirmed
capability gaps. Preserve the approved identity and scope. Continue independent
work if a step is blocked. For the next step, check the CLI again before
[command selection and validation](p9-pospal-cli.md).

1. **Verified business API or bundled helper.** Reuse a suitable authorized
   request channel with the approved identity, or establish the already approved
   owner session in an independent in-memory CookieJar / `request.newContext()`.
   Use only an established contract. No browser or cookie export is needed.
2. **Browser for a remaining gap.** Follow the host's browser instructions and
   explicit browser/profile/tab choice. Where no browser is prescribed, use a
   suitable configured lightweight headless route (Obscura, CloakBrowser or
   Playwright), then Tabbit if needed. Read the installed tool guidance first.
   With Tabbit use its stable launcher, tab ownership, recovery and cleanup rules.
   Inspect the same business form read-only for an interaction, UI-only field,
   required visual check or unknown contract. Do not install tools speculatively.

Maintain the selected identity and approved scope. A required browser-only
interaction cannot override a refusal, challenge, rejected login, access error
or store mismatch. Stop and use the approved same-identity reconnect process.
Never replay an uncertain write through another route. Do not print profile IDs,
debugging URLs, ports, browser inventories or session artifacts.

## Supplemental access only

The following tenant, session, credential and selector procedures apply only
to approved gaps. They do not configure or replace `p9-pospal`.

Enter through the user's authorized tenant or the [official PosPal site](https://www.pospal.cn/).
Historical work used `https://beta43.pospal.cn`; that is evidence of one deployment,
not a universal URL or authorization to select that tenant. Verify HTTPS and the
destination before entering secrets. Follow the official site's backend link when
the correct tenant entry is unknown.

**London is the default login.** For authorized supplemental reads reuse the
same London session across requested stores. A branch filter changes the
data requested, not the login identity. Pass only requested target IDs. Do not
add head-office data to a two-shop report or assume a combined stock balance.
Retain a specifically selected user or session. Check the actual store scope
returned by each module. Never use a second login to work around a refusal.

**P9 transfers also use London for all three writes.** In the separate
create, dispatch and receive workflow, reuse that one verified account for
CW and RR/Bow. Confirm the selected stores and the linked numeric IDs using
[the transfer form](stock-flow.md#two-store-transfer). This scope does not
extend to unrelated branch writes.

The [product helper](product-query.md) and [operations runner](operations.md)
can bind London as the unique parent or verify a single branch by store ID and
owner account using the authenticated selector. The runner rechecks the actor before
each submission. For other operations independently read `/Setting/Info`
and bind its identity/store ID to the expected target in memory.
A known API's scoped result or refusal establishes
its actual access outcome; opening its menu is not a prerequisite. Stop if identity
cannot be reconciled. Use a browser only for an approved interaction gap. Do not
treat login account, head office, field owner and operational store as interchangeable.
Recheck after a store/session change. Login success is not proof of edit or cross-store rights.

Use [Direct API](direct-api.md) for the owner login sequence and request helper.
The bundled direct helper lacks independent employee login. For an authorized
staff-only gap use the approved staff request context or normal sign-in flow.
The separate P9 PosPal CLI supports preconfigured staff and owner logins.

## Login modes

Public login-page inspection on 2026-11-27 verified these two modes and placeholders:

| Mode | Visible input sequence | Credential meaning |
| --- | --- | --- |
| `账号登录` | `请输入账号`, `请输入密码` | Store account and its password |
| `工号登录` | `请输入账号`, `请输入员工工号`, `请输入工号密码` | Store account, employee job ID and employee password |

The same password control changes meaning when the mode changes. Select the mode
first, then locate controls by the current label/placeholder and inspect the form.
Do not enter the owner's password into the employee-password field. Historical
successful logins cover owner mode; switching the employee form was verified without
submitting employee credentials. Employee login success and rights require a live check.

Use private same-process HTTP credentials/bindings without displaying values. When
interactive login is actually needed, use secure browser filling. If the available tool
would echo a secret in call arguments or logs, use a private user sign-in handoff or a
secure tool binding instead. Captchas, MFA, lockouts and rejected credentials go to
the approved sign-in/reconnect route; do not try other account blocks automatically.

## Read store information

Start with CLI `check`, `stores` and, for the signed-in store, `account` as
applicable. For **additional current-store details** outside CLI coverage,
`GET /Setting/Info` is the established direct read.
Match its store ID to the intended session/store, then privately return only the
requested fields. Parse the returned markup/data in memory; a page visit is a fallback,
and no save is needed to inspect details.

For **additional chain selector details** absent from CLI output, reuse the established selector data request
`POST /Account/LoadSubStoresWithGradeDDLJson`, with URL-encoded
`withParent=true` when the selector included the parent store. Do not substitute
an unauthenticated/HTML GET response for its JSON. Use the known request
contract and returned scope; inspect the selector only if that contract is unknown
or changed. Preserve exact IDs in memory. Verify which entries can
actually be opened. A dropdown is evidence of visible choices, not a complete
organization roster or proof of cross-store read/write rights. Recheck identity and
permissions after a requested store switch.

## Named settings and credential sources

These are the **bundled helpers'** settings. For the primary command see
[CLI setup](p9-pospal-cli.md#identity-and-setup). The selected session can supply access. For a
new login resolve only the login block and mode. Under the shared London mapping,
resolve its owner block once, even when only branch data is requested. Reuse established identity/store
mapping without asking again. Use only the designated actor and login mode.
Clarify an ambiguous identity before using the helper. Never elevate staff to
owner or use a branch login as an automatic fallback. These are supported names, not values:

| Entry | Purpose and requirement |
| --- | --- |
| `POSPAL_URL` | Optional authorized HTTPS entry URL; otherwise use the selected tenant/session or official entry |
| `POSPAL_STORE` | Optional credential block/section; map a display alias through existing project context. The current request takes precedence. |
| `POSPAL_LOGIN_MODE` | Optional `owner` / `staff`; reuse an established identity or infer the sole viable mode, clarifying only an actual ambiguity |
| `POSPAL_CREDENTIALS_FILE` | Optional runtime path to an explicitly selected private credential file; otherwise reuse the project's established file convention |
| `--store-map` (Python product lookup) | Trusted project JSON with a verified tenant, target store IDs and optional `sharedLogin`. See [Product query](product-query.md) for the schema. Keep credentials separate. |
| `master_account`, `master_password` | Head-office block. In Store Operations this is the London login for P9 reads, also available via the named `pospal_master_*` aliases. |
| `account1`, `account1_password`, `account2`, `account2_password`, `accountN`, `accountN_password` | Existing per-store blocks; `N` denotes the actual selected block number, not a literal variable name |
| `staff_id`, `staff_password` | Employee credentials for the explicitly selected store; required only for employee mode |
| `pospal_<block>_username`, `pospal_<block>_password` | Existing named owner blocks, such as `pospal_shop_username`; select `block: 'shop'`. `pospal_master_*` maps to `master`, and `pospal_accountN_*` maps to that numbered block. Supported in runtime, secure bindings and local files. |

The environment and authorized secret manager/vault may expose these same names.
Resolve each declared entry in this order:

1. Check its named runtime environment entry. Return availability only, never values.
2. If absent, use that named entry from the authorized secret manager, vault or account
   connection through the host's secure binding.
3. If absent/unavailable and local fallback is allowed, use an explicitly selected
   file, then the project's already authorized credential-file convention, otherwise
   the current workspace root `.env` / `env.txt`. Existing PosPal project instructions
   can point to a sibling `PosPalTouch Custom` project; resolve that established path
   instead of asking the user to select it again. Never crawl directories for secrets.
   A runtime value wins over a local value. A denial or rejected configured credential
   stops this path; it is not permission to fall back to another credential source.

Keep a store account and password in their selected block; an `account1` password
must not be borrowed for `account2`. Do not assume a block number identifies a known
store. Confirm the authenticated store. Employee mode uses that store's account
and `staff_id` / `staff_password`; it does not need the owner's password.

Accept an existing local file as UTF-8 data with an optional BOM. Split on the first
`=`, `:` or `：`, not later delimiters inside a value. Accept quoted values and legacy
Chinese store sections (`[section]` or an empty heading) using labels such as `账号` / `密码`,
`门店账号` / `门店密码`, `工号` / `员工工号` and `工号密码` / `员工密码`.
Preserve section boundaries and exact strings, including leading zeros, punctuation
and Unicode. Never execute/source the file. Do not split a password on every `=` or
infer labels from their secret values. Duplicate keys or ambiguous sections require
only a store/section clarification; never show the conflicting values in chat.
Named `pospal_<block>_*` aliases share the same selected block as section/numbered
keys. Conflicting aliases within one runtime/binding source fail; aliases do not
change runtime → binding → local precedence. Existing formats need no migration.

## Missing setup

For an authorized legacy operation only, check its declared runtime/secure
sources and existing session. If credentials are missing and setup is requested, copy the bundled
[placeholder template](../assets/pospal.env.template) to the project's established
private settings location or a selected private directory outside the skill package.
An ignored workspace credential file is allowed; confirm it is ignored before private
filling. The template contains no working values.
Tell the user to fill it privately, keep only needed store blocks and retain their
existing multi-store format if already present. Do not overwrite an existing file.
Do not add the completed file, screenshots of it or session cookies to the package.

Example Chinese guidance: “请在已约定的安全设置或本地凭据文件里私下配置对应门店；若本次需要员工、
微信或验证码交互，再在选定浏览器里登录。没有凭据文件时我可以先创建只含占位符的模板。只需告诉我仍缺少的门店别名；
不要在聊天里发送账号、密码或验证码。”
After secure setup is confirmed, recheck availability and live identity. Work such as
offline formatting or guide authoring can continue without credentials.

## Same-process access helper

The optional `scripts/access.cjs` uses Node.js 24+ standard library. It does not print,
submit login or open a browser. `resolveCredentials` checks runtime, secure bindings
and authorized local data in order, filters the selected block, and returns values
**only inside that process**. `bindings` is an in-memory object populated by the host's
authorized secure binding, not a secret pasted into code. `block` is `master`, an
existing `accountN`, or a named local store section. Map a user's alias to that block
using established project/session context. `expectedAccount` is an optional already
known account kept in memory; it is not a request for an account value in chat.

A legacy file with one unsectioned `账号` / `门店密码` pair is supported as `default`,
including its `工号` / `工号密码`. It may be selected without a block only when no
other account blocks exist. Never use that unsectioned pair to guess a multi-store
mapping. Local `POSPAL_STORE` / `POSPAL_LOGIN_MODE` are actually read by the resolver;
use the block key or existing section name, not an unmapped display alias.

For direct owner access, pass these options to `openSession` in [Direct API](direct-api.md).
The following `fillLogin` example applies only to a separately authorized
interactive step on a supported browser.
Use an already authorized Playwright-compatible `page` whose current origin/form
has been verified. Disable tracing, input-value logging, network credential capture
and filled-form screenshots before handling secrets. If the tool cannot suppress
secret recording, use private manual sign-in or a supported secure binding instead.

```javascript
const { resolveCredentials, fillLogin } = require('./scripts/access.cjs');
const access = resolveCredentials({
  block: selectedStoreBlock,
  identityMode: establishedIdentityMode,
  expectedAccount: knownAccountInMemory,
  bindings: secureBindings,
  projectDir: authorizedProjectRoot,
  projectCredentialFile: establishedProjectCredentialFile,
});
await fillLogin(page, access, { trustedOrigin: independentlyTrustedTenantOrigin });
// Submit the observed login form only when authorized; then verify fresh session identity.
```

Execute this within the browser's private local runtime; do not interpolate values
into CLI arguments, tool calls, generated scripts, console output or returned REPL
objects. Let the invocation finish with no credential-bearing result. `fillLogin`
chooses the proper mode and password meaning but intentionally does not submit.
The trusted HTTPS origin must come from the authorized tenant configuration or user
selection, not merely be copied from whatever page happens to be open. `fillLogin`
checks it initially and again after mode selection before every value is filled.
The helper cannot prove authentication or decide a store's business permissions.

If all required sources are missing, `createTemplate(privateFilePath)` creates the
bundled placeholder content using exclusive creation and returns only a boolean;
it never overwrites a file. Use a private location outside the distributable package.
For an established ignored workspace credential file, confirm it is ignored before
private filling. On Windows confirm suitable account-only file access: the POSIX
mode argument is not a Windows ACL guarantee. Do not create a new credential file
to bypass a denial. Run fake-data checks with `node --test tests/access.test.cjs`.

## Action scope and tests

Apply the current user's instructions and existing account permissions. Once a
specific business change is authorized, carry out its required form submission and
verification without a second generic confirmation. Missing target stores, units or
affected non-test objects are real scope questions; historical defaults from another
project do not answer them.

Only when live testing is separately authorized, use clearly designated `临时`, `temp`, `test` or equivalent
objects. Use an unambiguous name/prefix and verify the object is intended for testing;
a substring in a real customer's name does not make it a test object. Test permission
covers related test-only create/edit/delete and reversible trials within the requested
workflow. Do not rename a real object to acquire test permission.

For an authorized P9 payment test, verify the designated `void` method and
its exclusion from store accounts. If the approved web test needs payment, select the current exact `void` option and
verify that the tenant's payment record and amount match the test. This does not
remove inventory deductions, coupon/count-card consumption, member balances or
relationships to real objects. Check those effects separately. A missing `void`
option is not permission to substitute cash, bank payment, balance or a real refund.

Before testing, identify every related stock item, member entitlement, coupon rule,
store and payment record. Test labels do not authorize changes to linked non-test
objects, general ledger settings, bulk customer lists, public campaigns or staff rights.
Use existing authorization for those effects, or ask for the precise missing scope.
Retain audit history; cleanup means the authorized compensating action, not erasing it.

## Discover other visible modules

Check CLI capabilities first for each module and run the matching command. For an authorized visibility or
interaction gap use the supplemental order above. Typical
families include stores, product/category/supplier/unit metadata, purchasing,
inventory/stocktake/loss, transfers, members/levels/custom fields, promotions/cards,
reports, employee roles, store settings and online channels. This is a discovery list,
not a claim that all tenants expose them or that every visible action is authorized.

For each requested module record: visible menu name, store scope, readable list/detail,
available create/edit/confirm/delete controls, blocked controls and verification state.
Read-only inspection is enough to establish a form exists. Only a requested isolated
test or authorized business operation can establish a write succeeds. Do not submit
forms merely to enumerate capabilities. Do not alter permissions to reveal a menu.

Third-party coupons and courses were outside an older API investigation. That history
does not disable owned coupons, independent count cards or discovery of currently
visible web modules. A new visible module follows the current task, role and live
form; do not invent an endpoint or silently broaden the operation into native checkout.
