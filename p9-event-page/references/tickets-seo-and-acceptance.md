# Tickets, SEO and acceptance

## Ticket product and attendee fields

Use native Event Tickets / Event Tickets Plus and the site's actual commerce
provider. Inspect a comparable ticket and the target event's linked products.
Do not assume that a generic WooCommerce product linked in prose is an event
ticket. Do not create a second ticket because a save or API response was slow.

For each ticket verify:

- Correct event association, meaningful name, currency and fee. Make early-bird
  cutoffs, attendance-tier entitlements and on-demand differences explicit.
- Capacity/stock and whether limits are shared or ticket-specific. An expected
  attendance figure is not a stock setting. Preserve sold tickets and existing
  orders when changing capacity; check remaining availability rather than
  resetting stock to the original cap.
- Sale start/end as full dates and local times. Remove copied previous-year or
  expired windows. Resolve the intended window from the brief or established
  current P9 practice; ask if the difference affects the sale.
- Appropriate virtual/catalog visibility settings for the site's ticket
  workflow. Confirm the product is actually available on the event preview or
  public page, in the intended draft/published state.
- Ticket description and entry prizes agree with the page and source brief.
  State deferred prize delivery when approved; do not hide it in internal notes.

For separate early-bird and standard tickets, set the price and sale window on
each Event Tickets ticket in the event's local time. If the tickets share an event
capacity, use one shared pool and the provider's capped shared mode for any
lower tier quota. Verify the effective cap after saving the tickets and the
event. Check sale eligibility at the changeover.

Use Event Tickets' **Attendee information / Attendee fields / fieldset** settings
for required player questions. Inspect the live labels and field types and reuse
an appropriate existing fieldset. Follow the skill's WordPress access order.
Through SSH, use the installed Event Tickets API for field configuration. The
native UI is the fallback for settings that require it.

When a Wizards account email is requested or established as necessary for the
event, use a required **email** attendee field and explain that it must match
the player's Magic Companion / Wizards account. Do not silently substitute the
purchaser's billing email. In the source workflow an existing fieldset named
“Wizards Account (Companion App) Required” contained the slug
`wizards-account-companion-app`; look it up live rather than hard-coding its ID.
Native name/attendee email and the Wizards account email may be separate fields.

Use individual attendee collection when each ticket needs its own player
details. Check a quantity of **two**: both players must get their own required
fields. A single order-level required field does not satisfy this requirement.
For other games, collect only the specified relevant account/Player ID fields;
do not force a Wizards field onto non-MTG events.

## SEO and native event metadata

Use the installed native SEO plugin's supported fields (Rank Math in the source
workflow). A useful title includes game/format, location or P9, and the actual
event date; the description states material facts such as fee, format, place
and prize/qualification benefit without keyword stuffing. Preserve an existing
event's slug unless a change is requested or justified with appropriate redirect
handling. Check the canonical points to this event, not its source/template.

Verify the rendered `<title>`, meta description, canonical, robots state and
social metadata where configured. A title in page prose is not an SEO title.
Use one page H1 with native H2/H3 content structure. Avoid relying on an internal
SEO score as proof of accurate or effective SEO.

Check the native event schema through the rendered page. JSON-LD can be an
array or nested in `@graph`; inspect the actual Event and Offer objects rather
than only top-level `@type`. Verify name, correct timezone-aware start/end,
venue/address, URL, offer currency/price and availability. Prefer the event
plugin's valid schema over adding a duplicate hand-written Event. Do not imply
that SEO settings guarantee indexing or rankings.

Use the current P9 ticket and safety policies. In the source workflow the pages
were `/event-tournament-ticket-policy/` and
`/event-safeguarding-and-safety-policy/`, with `/contact/` for questions. Re-read
relevant policy wording before summarising financial terms. A previous event's
refund terms or a competitor's policy are not authority for today's promise.

## Acceptance procedure

Verify outcomes proportionally to the change. For a new full event page and
ticket, cover the following once after the final save. Repeat a check only for
a new change, failure or unresolved concern.

1. **Saved record.** Read event ID/status/slug/body, native date/location/cost,
   selected categories/venue and the ticket association. Compare with the brief
   and pre-edit snapshot. Reopen Divi after saving and open a representative
   Text/Heading module in its normal editable UI. A JSON block count alone is
   insufficient evidence of human editability.
2. **Player information.** Read the whole rendered description. Check core
   facts, rounds/Top Cut, entry prizes, thresholds and quantities. A Swiss-only
   tournament with Top 8 prizes must not acquire a playoff. Verify directions
   and policy links lead to the intended destinations.
3. **Desktop and phone.** Inspect actual screenshots at a typical desktop width
   and about 390 px phone width. Check legibility, no horizontal overflow,
   stacked cards/columns and a visible working booking action. Confirm there is
   no duplicate title, broken image, oversized blank placeholder or exposed
   HTML/code. Respect the site's shared layout rather than changing it globally.
4. **Ticket interaction.** Check displayed fee and availability. Select two
   tickets if per-attendee information is required, open the native registration
   interface and inspect each set of fields. Verify blank and malformed email
   rejection using non-personal synthetic test values when relevant. Do not
   complete a paid order or final registration merely to test a page. Restore
   quantity/close the test modal and remove any task-created test basket items.
   Never remove a pre-existing user basket item.
5. **SEO/schema.** Verify the rendered metadata and native Event/Offer. Record
   any limitation accurately. A healthy response status alone does not confirm
   correct content, sales or field validation.
6. **Writeback and handoff.** When requested, use separate public-page and
   WordPress admin-edit links in Head Start's **Event page** and **Edit event
   page** cells. Read back the exact cells. A Divi edit link can also be provided
   to the team as a convenience; do not replace a deliberately stored admin link
   without reason. Report the actual saved/published state and unverified steps.

For updates that touch only prose or a prize value, confirm that value, native
editability and relevant rendering; preserve and spot-check unrelated ticket and
SEO settings. Do not run unnecessary checkout or live transaction tests.

## What the completion report should establish

Return the public or preview link, editing link, draft/published state, and a
short description of what was built. For tickets also state the verified fee,
capacity and requested attendee-field behaviour. Identify essential information
still awaiting the user. Cite source links where useful, without exposing
private sheet contents or personal information in public copy.

Distinguish “prepared”, “saved”, “published”, “form verified” and “paid checkout
tested”. An untested paid checkout is a limit, not a failed event-page task.
