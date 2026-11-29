---
name: p9-staff-rota-calendar-update
description: >-
  Turn a handwritten or supplied P9 staff rota into checked, colour-coded Google
  Calendar shifts for CW and RR. Use for rota entry, bounded replacements,
  corrections, deduplication and all-day-to-timed conversion
  (手写排班、员工排班、两店日历、人员颜色、班次时间). Does not send rota notifications
  or change payroll, leave balances or employment terms.
---

# Staff rota calendar update

## Purpose and scope

Internal P9 workflow: transcribe the source, reconcile it with the two existing
shift calendars, make authorised changes, and prove the saved result matches.
Skill creation or invocation alone does not authorise live calendar writes.

## Language policy

Accept English or Chinese. Follow an explicit output-language request; otherwise
use the primary language of the request. Preserve names, identifiers, paths and
API field names. Use the same workflow in either language.

## Inputs and preconditions

- A readable rota image, table or precise correction; the year/date window and
  store assignments must be explicit or supported by the current conversation.
- The current user's scope: review/plan, update, or replace particular shifts.
  Use existing authorisation without asking again. A request to update permits
  the necessary bounded edits; unrelated deletion or notifications need their
  own scope. A replacement instruction permits removal of superseded rota rows
  only within its stated dates and calendars.
- An image reader for handwriting; authorised P9 Google Calendar read access,
  and write access for changes. Discover the current tool schemas before use.
- Read [runtime and targets](references/runtime-and-targets.md) for named
  settings, calendar hints, colour discovery, optional skills and access fallback.
  No other P9 package is required. Python 3.9+ with timezone data is optional for
  the bundled offline checker; manual row comparison is the fallback.

## Workflow

1. **Read the source and latest instructions.** Inspect the full image and its
   headings, handwritten changes, footnotes and date coverage. Build a source
   table with date/day, employee, store, confirmed hours, WFH/OFF/leave/TBC and
   source location. Keep uncertain readings as `Unknown`; pause only dependent
   changes. Resolve material ambiguity such as “the others” against the current
   staff set, including whether originally off staff are included. An unsent
   draft or queued message seen in a recording is not a submitted instruction.
2. **Discover and snapshot current state.** Verify the selected account,
   calendar names/IDs, access and timezone. Read all pages for both calendars
   over the full window, expanded occurrences and relevant recurring masters,
   exceptions and cancellations. Do not rely on employee-name search. Save
   `before.json` and protected-event/boundary evidence in the authorised local
   workspace's `calendar-audits/<London-date>-<topic>/`.
3. **Reconcile before writing.** Read [reconciliation and recovery](references/reconciliation-and-recovery.md).
   Expand the source into dated rows, apply later corrections, resolve each
   person's live colour across both stores, and compare with all existing rows.
   Save `expected.json` and `plan.json`: keep/create/update/delete, exact target
   IDs, scope, reasons and evidence. Preserve blanks, history, future records,
   unrelated events and single-day exceptions unless explicitly superseded.
4. **Apply the authorised plan.** Prefer supported Calendar tools/API. Use the
   configured browser for unsupported fields or failed conversion, following
   its recovery and tab-cleanup rules. Begin a new conversion path with one
   representative shift and saved readback. Apply bounded batches with
   checkpoints. Record each confirmed event ID; reconcile uncertain responses
   before retrying. Never restart a partly completed batch blindly.
5. **Verify against the source.** Independently reread both complete calendar
   windows into `after.json`, normalise without dropping unexpected rows, and
   compare every employee/date/store/segment/title/time/colour with the source
   table. Use the offline checker as described in the reconciliation reference
   or do the same comparison manually. Check closures and split shifts, then
   inspect protected records and affected recurrence exceptions. Visually check
   representative saved shifts and all exceptional dates when available; label
   visual verification separately if unavailable.

## Output and completion check

Return the actual date window and timezone, calendar links, counts by store and
action, timed/all-day totals, unresolved items, and the audit-directory link.
Separate saved/read-back results from planned or uncertain operations. Report
`Unknown` rather than inventing a missing value. Never use historical event
counts as acceptance targets.

Before reporting completion, reread these rules and check:

- Source and latest corrections agree with all saved rows; no missing, extra or
  duplicate shifts. Confirmed hours remain in titles and actual event times.
- Staff colours are distinct and consistent across stores. WFH, OFF and TBC
  semantics survive; legitimate split shifts and recurrence exceptions remain.
- Protected records are unchanged; no unintended Meet, attendees or reminders.
  Every attempted write has a confirmed outcome or is explicitly unresolved.
- State incomplete access, coverage, visual checks or other verification gaps.
  Never claim completion from a save click, counts alone or an assistant report.

## Example requests

- “Turn this handwritten December rota into the CW and RR calendars. Keep one
  colour per person and put confirmed hours in both titles and event times.”
- “按这张手写排班更新两店日历，只改指定月份；同一人跨店保持颜色一致。”
- “把这些全天班次改成实际起止时间，保留标题；没写工时的 WFH 仍保留全天。”

Maintainers: [validation and test limits](references/validation.md) records
source evidence and package checks; it is not required for ordinary rota work.
