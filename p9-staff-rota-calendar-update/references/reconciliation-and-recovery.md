# Reconciliation and recovery

Read while building the plan and again when a write fails.

## Source decisions and event form

- Later submitted corrections override the image only for their stated scope.
  Do not turn a historical holiday exception or supplementary weekly shift into
  a permanent rule. Validate weekday against the actual year and date.
- Expand a weekly template only through the authorised end date. Prefer dated
  one-off shifts for a bounded monthly rota. Do not create an unbounded series
  merely because handwriting uses weekday headings.
- A blank cell does not authorise deletion or prove OFF. A blank date outside
  the supplied coverage remains untouched. Explicit closure/OFF removes only
  superseded rota entries when that removal is within the user's instruction;
  it does not delete unrelated events or create a working shift.
- For new rota entries, put confirmed hours in both the title and actual start/
  end fields. Preserve the existing title when converting old all-day shifts.
  A current explicit instruction to retain all-day formatting takes precedence.
  Existing all-day entries are not converted by a colour-only or rename task.
- Keep WFH without stated hours all-day; keep its calendar placement when
  supported by the current source. Do not invent work hours or a store visit.
  For an ordinary on-site row with unknown hours, resolve the missing hours or
  retain a pending row; do not silently make it a completed timed/all-day shift.
- Preserve conditional text such as `TBC` or “if possible”. Separate confirmed
  hours from an unconfirmed extension; the actual event covers only confirmed
  hours unless the current user authorises a provisional interval. Where no
  hours are confirmed, defer the timed write and report the uncertainty.
- Resolve shorthand such as `12–6` using the source's established business-hour
  convention and record `12:00–18:00`; ask when AM/PM or an overnight end is
  unclear. Never guess minutes, paid breaks, overtime or a legal conclusion.

## Comparison and recurrence

Compare canonical employee, London date, calendar/store and full time segment.
One person can have two legitimate non-overlapping shifts at different stores
on one day. Exact duplicates are additional active events for the same intended
segment, not merely a repeated employee name. Check overlaps across stores and
ask about source conflicts; do not erase one of the shifts automatically.

Read complete bounded event lists, all pages and relevant recurring masters.
Keep master ID, occurrence ID, original start, exception fields and cancellations
in the snapshot. Use instance scope for date-specific changes. Before changing
an entire series, protect every exception and prove the new series cannot alter
history or future dates outside scope. If the tool cannot safely bound a series,
edit individual occurrences or pause that series operation. A series rename can
restore old template hours; reread affected exceptions after any series edit.

Google documents expanded instances, original-start identity and instance edits
in its [recurring events guide](https://developers.google.com/workspace/calendar/api/guides/recurringevents).

Save a plan row for each action: source reference, old/new values, calendar and
event/occurrence IDs, action, scope and reason. Keep unchanged rows too, so a
retry can subtract already-confirmed work. Deletion candidates need both a
source/override reason and authority for their exact dates. Patch existing IDs
where practical; do not create duplicates to work around an unsupported field.

## Writes and recovery

Use actual tool schemas and their timezone rules. For a direct Google Calendar
event representation, timed `start`/`end` use `dateTime` with valid date-specific
offsets and `timeZone`; all-day fields use `date` with an exclusive next-day end.
Do not leave both representations set when converting. Wrapper tools may use
different argument names; this guidance is not a wrapper request-body template.
See the [Google event resource](https://developers.google.com/workspace/calendar/api/v3/reference/events)
for the two time representations, timezone and exclusive end semantics.

New shifts should not create meetings, attendees or unintended reminders. Where
supported set `add_google_meet:false` and `self_attendance:"omit"`, omit invitees
and disable default reminders unless the task specifies otherwise. Verify saved
`hangout_link`/conference data, attendees and reminders. Do not issue invitations
or send rota messages as a side effect.

- **Invalid input / HTTP 400:** stop that batch. Recheck the actual schema,
  offset, start/end and all-day fields. A historical `Invalid start time` error
  did not establish its root cause. After a concrete correction, try one shift
  once and read it back. If still unsupported, switch to the authorised browser
  route with one verified pilot; do not keep repeating the same rejected call.
- **Timeout/uncertain save:** reread the exact event and bounded window before
  retrying. If already correct, record success without rewriting. If confirmed
  absent/unchanged, retry that missing action once. If state is still unknown,
  stop the affected batch and preserve the checkpoint.
- **Browser block / HTTP 403:** use the browser skill's bounded recovery and
  inspect the last batch's saved state before continuing. A service permission
  denial needs secure reconnection, not a different account or an access bypass.
- **Not found / HTTP 410:** refresh occurrences and cancellations. Do not replay
  the whole deletion list. Apply one reconciled correction to confirmed remaining
  targets only; stop if the same stale-state failure recurs.
- **Rate limit:** respect the returned backoff, keep the checkpoint and reduce
  batch size. Stop after one unsuccessful resumed batch and report the remaining
  work. No unbounded retries.

## Offline audit helper

Run from the installed skill folder; the following bundled example is synthetic:

```sh
python3 scripts/check_rota.py tests/example-audit.json
python3 -m unittest discover -s tests -p 'test_*.py'
```

For a real run, give `check_rota.py` the path to the task's canonical audit JSON.
The file has `time_zone`, inclusive `window.start`, exclusive `window.end`,
`calendar_ids`, `coverage_complete`, `expected` and `actual`. Set coverage true
only after complete paginated, recurrence-expanded reads of both calendars.
Each row has `date`, `employee`, `calendar_id`, `location`, `title`, `all_day`,
`start`, `end`, and a resolved six-digit hex `colour`. Expected rows also need
`source_ref`; actual rows need the persisted `event_id`. Use offset-aware ISO
timestamps in the selected zone's local time and offset for timed rows; normalise
UTC provider output into that zone first. Use date strings for single-day all-day
rows. Include
every active rota event, even unmatched/old-spelling entries. List unparseable
active events under `unmapped_events`; never drop them to make a check pass.

Optional `protected_before` and `protected_after` objects hold event-identity to
semantic-field snapshots for unrelated events, boundary dates and recurrence
exceptions. Exclude volatile metadata (such as updated timestamp) from these
comparisons. Supply both or neither. A check without them reports protection as
unverified; the workflow still requires an independent protected-record check.

The helper checks input/time validity, expected colour uniqueness/consistency,
exact row multiplicity, duplicate readback identities and supplied protection
snapshots. It prints JSON; exit 0 means supplied rows match, 1 means differences,
2 means invalid/incomplete input. It does not authenticate a capture, read Google
Calendar, inspect handwriting, settle overlaps/TBC, or verify meeting/reminder
fields. Keep those source, coverage, metadata and visual checks separate. A
synthetic pass is never evidence of saved live shifts.
