---
name: p9-event-management
description: >-
  Reconcile P9 events across the WordPress website and Event Tickets, P9 store
  Google Calendars, Slack MONTHLY EVENTS and each game's official sanction system.
  Use for cross-platform event audits, schedule alignment, coordinated updates
  and verified link writeback (赛事统筹、月度活动对账、多平台同步、赛事申报状态、链接回写).
  Route standalone website or sanction-system work to the corresponding P9 skill.
---

# P9 Event Management

## Purpose and scope

Coordinate a single event or a bounded schedule across the P9 website and
tickets, store calendars, Slack and official sanction systems. Establish the
event facts, compare the requested records, apply authorised changes and verify
each result. For standalone website work, use `p9-event-page`. For standalone
work in a game's official sanction system, use `p9-game-tournament-management`.

## Language

Accept English and Chinese. Follow the requested output language or the primary
language of the request. Preserve official names, IDs, settings and paths.
Apply the same workflow in both languages.

## Inputs and preconditions

- Take the event or date range, stores, requested surfaces and intended outcome
  from the request and established context. Default a general cross-platform
  audit to the four surfaces above. Use Europe/London and retain source
  timezones. Verify CW or RR and the actual venue when an event is off-site.
- Resolve access through the connected P9 WordPress, Google Calendar and Slack
  accounts and the relevant game organiser account. Use the configured host
  tools and reuse the authorised session. The component skills govern any
  platform-specific credentials and fallback.
- Load the required component through the host's skill discovery before its
  segment. Pass the verified record IDs, confirmed facts, evidence and exact
  authorised action. Each component returns readback, links and any gaps.

| Segment | Required component and result |
| --- | --- |
| P9 website and tickets | `p9-event-page` for the WordPress event, page and ticket workflow. Obtain the event ID, public and admin links, draft or published state, and ticket readback. |
| Official sanction systems | `p9-game-tournament-management` for the relevant game's portal procedure. Obtain the verified host account, event ID, status and direct link. Follow its support boundaries for each game. |
| Calendar, Slack and other destinations | Use the authorised native connector or the host's applicable skill for the destination. Use Google Sheets or Google Docs for an authorised write to that type of Drive record. Use the configured browser skill when an authorised UI step is required. Obtain the exact record and saved field or section. |

If access or a required component is unavailable, report the affected surface
and the connection or installed skill it needs. Continue independent checks and
use supplied records as evidence, labelled with their source and date.

## Workflow

1. **Set scope.** Establish an exact event or date window, stores and allowed
   actions. An audit or comparison authorises reads. An approved correction
   authorises the specific writes needed for that correction. Publishing a
   public page, activating ticket sales, sending a message, submitting an
   official sanction, cancelling an event and reporting results each follow the
   applicable authorisation.
2. **Read and reconcile.** Follow the [surface and writeback guide](references/reconciliation.md).
   Read relevant records from each requested surface and match by game, event
   type or programme, local date, time, store and actual venue. Use verified IDs
   or links where available. Record the observed values by surface and cite their
   sources. Resolve each conflict using the latest explicit user decision or the
   approved source for that field. Separate observed platform state from planned
   business facts. Surface unresolved material conflicts and continue independent work.
3. **Apply changes in dependency order.** Reuse existing records. Use the
   component procedures for website and official system changes. Use the native
   Calendar and Canvas workflows for authorised records and sections. Verify the
   originating record before propagating its date, status or link to another
   destination. For a public page, verify the publication and policy checks from
   `p9-event-page`. When a write is uncertain, read the target before any retry.
4. **Write back verified links.** Resolve each authorised destination independently.
   A Google Drive record, website page, Calendar event, Slack Canvas section or
   any other designated record may receive the update. Identify the exact
   field, cell or section, the intended audience and the link it needs.
   Keep public booking links and organiser or admin links appropriate to the
   destination's audience. Preserve unrelated content and access. Reopen every
   edited destination and verify the links and status there.
5. **Report the outcome.** Give the scope and one row per material discrepancy or
   action. Include the event, store, relevant local times, affected surface,
   what was confirmed or corrected, and a link or record ID. Identify any
   pending decision, inaccessible surface or uncertain outcome. Distinguish
   successful readback from a proposed change.

## Completion checks

- Checked every requested surface for the bounded period and confirmed the
  relevant store, filters and pagination. Report any coverage gap.
- Verified changed records, public page and ticket state, calendar or Canvas
  fields, official sanction status and authorised link destinations separately.
- Kept speculative facts out of published material and sensitive data out of
  logs, public pages and links shared outside their intended audience.

## Examples

- “Audit January events for both stores against the website, tickets, calendars,
  MONTHLY EVENTS and official sanction systems. Report the differences.”
- “这场比赛按我确认的 10:30 同步到官网、CW 日历和 MONTHLY EVENTS，再把确认后的公开链接回写到指定的 Google Drive 文档和日历条目。”
