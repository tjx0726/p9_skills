# Event reconciliation and writeback

Read this guide when matching records across surfaces, applying corrections or
writing back verified links.

## Evidence to reconcile

For each event keep the game, programme or format, confirmed date and venue,
store or organiser account, registration or doors time, first-round time,
planned end, event status, and relevant record identifiers. Add ticket price,
availability, capacity and sale window, official programme and status, and
public registration details when relevant. Capture the source for each material
value. Distinguish expected attendance from sellable capacity and a time
estimate from a confirmed time.

| Surface | What to inspect |
| --- | --- |
| P9 website and tickets | Verify the WordPress event ID, date and venue, draft or published state, player-visible copy, public URL and ticket or external registration path. Verify ticket association, price, capacity, stock and sale window separately. Follow `p9-event-page` for site procedures and policy acceptance. |
| Google Calendar | Resolve the requested calendar and exact event ID. The usual store event calendars are `P9 CW Events` and `P9 RR Events`. Use a bounded search in Europe/London. Match occurrences and exceptions individually and retain other dates in a recurring series when the request covers one date. |
| Slack | Locate the `MONTHLY EVENTS` Canvas in `#heads-up` or use the specified Canvas. Read the requested month, its checklist and how it treats specials and weeklies. Use the current section IDs and preserve neighbouring content and checklist states outside the requested change. |
| Official sanction system | Select the game, programme, organiser and correct date or season in its official system. Record sanction or application status, relevant deadlines, event ID and any player-facing link independently of the website. For programmes with multiple required records, such as an MTG RCQ, verify each independently. |

## Resolve differences by field

- Apply the user's latest explicit decision for the field. Otherwise identify
  the approved event plan, designated record or schedule for event facts.
  A Drive document or spreadsheet can be the authority when designated for
  that task. The sanction system establishes official status and programme
  requirements. WordPress and its ticket provider establish current public
  page and ticket state. Calendar and Canvas establish their current schedule
  or announcement state.
- Compare like fields. Doors or registration time may differ from the first
  round. An estimated finish may differ from an official time. A store
  organising an off-site event may have a different address from the venue.
- Check coverage before declaring an event absent. Read relevant pages and
  filters. A website draft, unavailable ticket, calendar-only booking,
  omitted recurring week, and officially listed event are different states.
  Compare official submissions with the actual programme and series. A
  special event and a weekly entry at the same time need confirmation before
  treating them as duplicates or changing either.
- Use the authorised scope and independently verify a change through the
  actual saved record or public view. If a write response is uncertain, check
  whether it landed. Retry only the missing portion after resolving the cause.
  Report incomplete or unverified surfaces without restarting verified work.

## Link writeback

For each requested destination record its service, exact object ID or URL,
exact field, cell or section, intended audience and the verified link or status
it will receive. Use the requested or agreed destination. Examples include
Google Drive documents or spreadsheet cells, a website event page, a Google
Calendar description, and a Slack Canvas entry.

Keep the public URL, organiser record URL, and WordPress admin-edit URL
distinct. Use staff links in authorised staff destinations. Preserve existing
unrelated links, formulas, event metadata, and access. Re-read each modified
field and report its link and verified value. If a destination or field is
ambiguous, provide the verified links in the handoff and resolve the target
before editing it.
