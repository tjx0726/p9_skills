---
name: p9-game-tournament-management
description: >-
  Verify P9 organiser login, store access and event views in EventLink, Fanfinity,
  FAB GEM, Bandai TCG+, Riftbound, Yu-Gi-Oh! KCGN and Elestrals. Register a Magic
  RCQ against a paid Fanfinity kit, or schedule and update MTG events in Wizards
  EventLink using the official template that matches the event type or an
  authorised Custom fallback
  (赛事平台登录、门店赛事查询、RCQ登记、添加赛事、EventLink模板、科乐美协议).
  Use for each game’s official sanction system. Route multi-surface event work
  to p9-event-management.
---

# P9 Game Tournament Management

## Purpose and inputs

Use this skill for game-specific operations in official sanction systems,
including account checks, event lookups and supported registrations or edits.
Start with the requested platform, store and action. For several platforms,
complete one before starting the next. Fanfinity registration and EventLink
scheduling are separate actions. Use `p9-event-page` for P9 website pages and
ticketing, and `p9-event-management` to coordinate multiple surfaces.

For a create or edit request, reconcile the latest confirmed details from the user, the designated event brief or tracker or the P9 event page. Take the event identity and type, local date and start, actual venue and format. For EventLink, also take the expected finish, price/currency, capacity, pairing method, REL and playoff setting when applicable. Check the programme and its applicable season, round or set when selecting a template. Ask about a missing value only when it affects the intended action and cannot be resolved from authorised sources.

Access verified on 30 November 2026. “Fresh” means that the test supplied the configured credentials in a new headless browser.

| Game or programme | Portal and procedure | CLI name | Verified access |
| --- | --- | --- | --- |
| Yu-Gi-Oh! | [Konami Card Game Network](references/konami.md) | `konami` | Fresh and existing session, Bow tournament list |
| Magic: The Gathering | [Wizards EventLink](references/wizards.md) · Calendar, event-type templates and Custom scheduling | `wizards` | Fresh, selected store calendar. Both branches available in the store chooser |
| Flesh and Blood | [GEM Retailer Center](references/fab.md) | `fab` | Fresh, both configured division dashboards |
| Magic EMEA Regional Championship Qualifiers | [Fanfinity Retail Support](references/fanfinity.md) · Paid kit registration | `fanfinity` | Fresh and existing session, filtered Upcoming Events |
| Digimon, One Piece, Gundam | [Bandai TCG+ Event Manager Web](references/bandai.md) | `bandai` | Fresh and existing session, P9's three-game event calendar |
| Riftbound | [Riftbound Gaming Network](references/riftbound.md) | `riftbound` | Existing session, Canary Wharf organisation. Fresh entry redirects to interactive Riot sign-in |
| Elestrals | [Play! Elestrals](references/elestrals.md) | `elestrals` | Fresh personal account and public event details. Store organiser role unverified |

## Language

Accept English and Chinese. Follow an explicit output-language request. Otherwise use the primary language of the request. Keep official control labels, configuration keys, event IDs and store names verbatim. Apply the same workflow in either language.

## Workflow

1. Read the selected portal procedure. Identify the account, game, event date or date range and branch needed for the request. A login-only check can proceed without an event ID or date. Use Europe/London for P9 event times and retain the source timezone for conversion.
2. Reuse the selected or already signed-in browser session. Use the installed `tabbit` skill for visible navigation when available. An explicit cold-login check uses a fresh headless context and the provider's normal UI on the supported route. A working session and a successful credential test answer different questions. [Setup, modes and commands](references/runtime.md)
3. Resolve only the settings in the selected procedure. Check runtime environment, then an authorised account connection or secrets manager. Use the operator-designated local file for missing entries only when authorised. Stop at a denied connection, rejected credential or human verification step. Preserve the signed-in session.
4. Check the provider's positive login marker. Verify the store or division on screen before attributing events to it. For an event lookup, check the selected game, dates, filters, page and event identifier. Record an empty result only when the page explicitly confirms it or the complete requested view has loaded. An account menu confirms a personal session. Store-management controls provide separate evidence of organiser access.
5. For an authorised registration or edit, use the native portal form in the configured browser. Load the `tabbit` skill through the host when that is the configured browser. Provide the verified portal, store and event details. If the host permits an equivalent browser when Tabbit is unavailable, use it. Follow the selected provider's duplicate check, form and saved-state verification. If the write outcome is uncertain, independently reopen the target before retrying. Retry once if the write is confirmed absent and the cause has been addressed. Report an uncertain state if the portal cannot establish the outcome.
6. Return the platform, displayed store or role and outcome. For access checks, return the method, login status and verified event view. For writes, include whether you created, reused or updated the event, the date/time, visible reference or ID, status and direct record link. Include the EventLink Companion code if shown and explain any venue or template limitation. Label unresolved values “unverified” or “未核实”. When authorised, write verified status and links to the specified destinations. A Google Drive document or sheet, website event, Calendar record, Slack Canvas, or another designated destination may receive them. Identify the exact record and field or section, use its native workflow, preserve other content and confirm the saved result. Keep organiser links appropriate to the audience. Record website publication status only after verification.

## Authorisation and privacy

P9 authorises the agent to click **Accept All** on the recurring KCGN sign-in agreement whenever it appears. Apply the matching conditions in the [KCGN procedure](references/konami.md).

The bundled commands cover login and reading. The linked Fanfinity and EventLink procedures cover authorised writes through the browser. A request for research or a login check authorises no event changes. Keep kit purchasing, programme-invitation acceptance, cancellation, changes to public visibility and results submission within their own requested scope.

Use only the visible account controls or an official documented integration with the necessary access. Keep credentials, cookie jars, one-time codes, browser storage, raw sign-in snapshots, callback URLs and player records out of logs and distributed files. Limit the output to data the operator requested.

## Failure handling and verification

A blocked headless sign-in can coexist with a healthy existing session. Report both outcomes. For human verification, let the operator complete the normal step in their visible browser and recheck that same tab. For missing access, explain which P9 portal or store must be connected through the usual private setup and recheck once it is available. An absent optional store filter or optional Tabbit installation can use the documented default or alternate route. The [runtime guide](references/runtime.md) includes dependency checks and failure results.

Before reporting success verify the official host, the private-page marker and, when requested, the branch and event identity. An empty shell, public event listing or outstanding invitation alone cannot establish store permissions.

## Example requests

- “Check whether the Bow Yu-Gi-Oh! organiser login works and how many tournaments appear on the first page.”
- “用现有会话打开 Bandai TCG+ 的 My Event List，列出门店可见的游戏。”
- “从空白会话验证 Magic EventLink 能否打开指定门店日历，用英文回复。”
- “Register this Standard RCQ in Fanfinity using a paid kit from the matching round.”
- “在 EventLink 的 P9 Card Game London 登记这场 RCQ。先查有没有同一场和对应轮次的官方 RCQ 模板，模板不可用就建 Custom。”
- “Schedule this prerelease in EventLink using the template for the confirmed set.”
