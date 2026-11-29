# Drive inventory, filing review and searchable audit

Read when the task asks for an inventory, reviewable filing proposals or a searchable record of changes. Routine filing of one known output does not require a whole-Drive inventory. Use the same private checkpoint throughout; the inventory, proposal and results are successive views of the work, not separate sources of truth.

## 1. Establish a dated inventory

- Record the account, selected roots/folders, observation time in the task's business timezone, exclusions and listing limitations. Resolve scope using [locations](locations.md) before traversal. Inventory only the authorised selection; do not expand into personal workspaces or shortcut targets merely to fill a report.
- Exhaust relevant listing pages. Track each folder as fully listed, partially listed, excluded or unreadable, with any outstanding continuation token. A root listing does not establish recursive coverage. Say which areas remain incomplete instead of calling the inventory exhaustive.
- Key objects by Drive ID, keeping name, type/MIME, URL, parent IDs and observed path. Include owner/access, relevant dependencies and content evidence when available or needed for an action; use `null`/`unknown` where unavailable. Separate a shortcut from its target and a copy from its original. Identical names are not evidence of duplicate contents.
- Inspect unclear candidates using an appropriate reader: an untitled sheet can contain active orders, a blank file can be a retained template, and a folder can be an automation input. Record what was inspected and what remains inferred. Do not classify a file as obsolete, duplicate or empty from its title, age or missing size alone.
- Preserve the initial names/parents as the before snapshot. Subsequent readbacks update current state and history without erasing where the object came from. Treat old receipts and Computer History as evidence of past observations; they do not replace current provider checks before a new mutation.

## 2. Make proposals reviewable

Give each review item a stable number and retain it across corrections/resumption. Keep its Drive ID alongside the number; never remap an old approval to a newly sorted row. A useful review table is:

| Field | Required meaning |
| --- | --- |
| Item / object | Stable review number, Drive ID, current name/type and link. |
| Current location | Observed parent IDs/path and observation date. |
| Proposed action | Exact move, rename, archive, review-stage, copy, Bin or retain action. Show proposed name and destination ID/path; mark an unresolved destination instead of inventing an ID. |
| Reason / evidence | Business classification and content/dependency evidence, distinguishing facts from inference. |
| Preconditions / impact | Access/ownership compatibility, linked records, unresolved identity/version facts and any required decision. |
| Decision | `pending`, `approved`, `deferred` or `retain`, tied to the user's actual instruction and exact action. |
| Execution | Separate operation state and verified result; approval alone is not execution. |

Use functional categories and the existing naming rules. Offer a concrete recommendation for uncertain items, leaving them in place until the relevant fact or decision is resolved. Finish the inventory/filing task before proposing unrelated policies or automation.

Translate grouped instructions into exact item decisions: “approve 1–42, defer 43, keep 44” applies only to those items/actions. A deferred installer needs its source/version checked; it is not approved for cleanup by default. An approved move does not itself approve a new copy, changed ownership or broader sharing. When the current task already authorises the exact actions, proceed without asking for the same approval again. When approval is missing, deliver the concrete plan before asking for that decision; continue independent work.

## 3. Execute and reconcile decisions

Use [filing and access](filing-and-access.md) for pre-write checks, master identity, access and bounded recovery. Do not execute during an inventory-only or proposal-only task.

- Link every operation to its review number and exact authorised effect. One item can need several operations, such as a folder creation, move and rename; record those separately. A partially verified item remains incomplete.
- Keep approved, deferred, retained and unanswered items distinct. Verify explicitly retained items when needed to establish they were unaffected. Later user restoration/keep decisions supersede a stale cleanup plan.
- An ownership exception requires an explicit resolution. If the user authorises a company-owned copy while keeping an externally owned original, record both IDs, original/copy relationship, destinations and access checks. Verify the copy's contents and the retained original independently. Do not count the original as moved or deleted, or apply that exception to other items.
- Reconcile inherited effects of a parent-folder move or Bin action on its selected descendants. Record the affected children and actual trash/current-parent state where supported. Do not report them as separately selected deletions or as still in the review folder. Inaccessible children remain an evidence gap, not a confirmed outcome.
- Preserve operation history, including restores, retries and corrections. Keep initial location, last verified location and observation time separate. If an object disappears from one listing, do not infer Bin or permanent deletion without positive evidence.
- Count unique reviewed items, operations and affected objects separately. A folder action may affect many objects; move plus rename is two actions on one object. Summarise approved items verified complete versus outstanding, and list deferred/retained/pending decisions separately. Do not add these categories together as “completed changes”.

The existing operation states are `planned`, `confirmed`, `failed` and `unknown`. `confirmed` requires the relevant readback; a response lost after a write stays `unknown` until reconciled. A verified retain decision can close a review item without becoming a move/delete count.

## 4. Produce the searchable record

Use the reconciled ledger rather than the proposal list as the source of completed-change claims. Preserve unexecuted proposals as clearly pending/deferred records when useful to the requested report. Reuse an existing authorised audit/report source where available; no maintainer-specific builder or pathname is required.

A private ledger may use JSON or CSV with these logical fields; preserve compatible existing field names rather than forcing a migration:

| Field group | Contents |
| --- | --- |
| Scope | Account, roots, `as_of`, timezone, coverage/exclusions and limitations. |
| Identity | Stable review number, object ID/type/link, original/copy/shortcut relationship when applicable. |
| Proposal and decision | Proposed action/destination/name, reason/evidence, user decision and its scope. |
| Before / current | Initial name/parents/path, last verified name/parents/path, trash state, ownership/access observations and verification time. |
| History / outcome | Operations in order, action/state/readback evidence, outstanding checks and batch/change reference when applicable. |

Keep private evidence in the authorised workspace. Report generation does not itself authorise a Drive upload, website publication or team message. If cloud filing is requested, use the existing output-routing rules.

For a requested searchable HTML report or the existing guide's audit view:

1. Choose its audience first. Keep a private audit separate from a guide-safe projection. Apply the complete [guide publication boundary](guide-maintenance.md#publication-boundary-filter-the-whole-payload) before serialising any guide HTML, data, index or export; apply it to historical source paths too. Private IDs and titles cannot be embedded just to support search.
2. Show the observation date, coverage, limitations, outcome counts and exceptions. Identify it as a static snapshot unless an actual refresh mechanism has been implemented and verified. Do not imply later Drive changes will appear automatically.
3. Search permitted original/current names, old/current locations, action and notes. Provide combined filters for action, business area, file/folder type and status; include batch/change when there are several. Filters combine rather than resetting one another. Keep result and total counts clear and provide a reset control.
4. Expose per-item details with the stable review number, permitted Drive link, previous/current location, actual action, status and history. Distinguish archive, `98 Trash (for reviewing)`, system Bin, copy and restored outcomes. A historical source location is not a claim of the current location. Treat names and source text as data when generating HTML/CSV.
5. Provide CSV export of permitted records with previous/current names and locations, action and status. Label whether export contains filtered results or the full permitted register. Preserve the existing full-register export when updating the guide; do not silently change its meaning.
6. Verify the result against known records: search an old name/location and a current one; combine at least two filters and compare exact item IDs/counts; check a zero-result query and reset; open a detail/link; parse the CSV and compare its selected records and fields. For a guide-safe projection, check excluded markers are absent from source/data, search, details and exports, not merely hidden visually.

When a native guide update is authorised, preserve the existing guide-first navigation and unified major-change register using [guide maintenance](guide-maintenance.md). Link subordinate file history to its existing major-change entry; a new audit run does not necessarily represent a new major change. Keep save, publish and audience verification separate. A local/private searchable report can be complete while publication remains pending.
