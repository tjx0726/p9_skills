# WordPress and native Divi

## Select and preserve the record

Discover the connected WordPress tools and exact ability schemas. On the P9 site
observed on 2 December 2026, The Events Calendar used `tribe_events`; the
connector exposed `mosmcp__cpt-get` and `mosmcp__cpt-update` with `post_type` and
`id`. These are discovery leads, not an instruction to guess unsupported calls.

Read the full existing post body and relevant metadata before an update.
Capture IDs/values for venue, event start/end/timezone/cost, categories, featured
image, layout, linked tickets and SEO. Keep any backup private. A preview or
truncated metadata field is insufficient for exact restoration. Do not dump
large embedded images, credentials or unrelated private records into logs.

For a new event, create a distinct native event and attach its correct venue and
categories. Duplicating a previous event can also duplicate ticket, stock or old
sale-window configuration: inspect the result before enabling sales. For an edit,
preserve the event ID, established slug, tickets and existing orders unless the
user requests a change. Keep native event date/cost/location and visible Divi
facts consistent. An external venue is not automatically CW or RR.

Use a current comparable P9 page for style. The Birthday Bonanza Standard RCQ
at `https://www.p9card.games/event/mtg-standard-rcq-london-23-january-2027/`
was converted to native Divi in the source workflow. Re-read it before reuse;
its facts, dates, IDs, prices and prize thresholds are not reusable defaults.

## SSH

Use the configured connection for the intended environment. Confirm the live
WordPress installation and event ID before running WP-CLI. Use WordPress and
the installed plugin APIs so their normal save hooks run. For a brief scoped
script, the P9 installation has supported `wp eval-file -` on standard input.

Before writing, confirm the current record and the installed API for the exact
operation. Apply changes only to the requested records and fields. For an
existing Divi page, preserve its native module data and builder settings when
editing the body. If the saved modules are correct and the page still renders
old styles, regenerate the affected page's Divi assets and verify the result.

## Design for a human editor

Use native Section → Row → Column → module structure. A useful page order is:

1. Brief introduction and key facts: date, first round, entry, capacity.
2. Venue/directions and a clear booking button.
3. Tournament format, rounds and Top Cut or explicit Swiss-only structure.
4. Entry prizes and performance/placement prizes, including attendance tiers.
5. Preparation/account requirements, then relevant policies/contact.

Adapt this to the event rather than inserting irrelevant sections. Let the native
event template supply the page title/H1; content sections normally use H2 and
prize tiers H3. Use separate text modules for distinct values/prize placements
and meaningful admin labels. Ordinary paragraphs, links and bullet lists inside
a Text module are normal rich text. Keep page layout, spacing, backgrounds,
borders, fonts and responsive behaviour in Divi controls rather than hand-coded
inline styles, CSS tables or a single code block.

For four key-fact cards, four desktop/two phone columns work well. Two prize
tiers can sit side by side on desktop and stack on phone. Use a native Button
with visible contrast and a verified booking destination. For the native
Event Tickets form observed in the source workflow, the anchor was
`#tribe-tickets__tickets-form`; verify its presence before reusing it.

Insert suitable approved images using native Image modules with useful alt text.
Check external-image provenance and any user constraint. If the team will add
artwork, keep that area simple and editable, with no broken image or generated
banner. Avoid carrying over an unrelated set logo or another retailer's image.

Do not alter shared/global headers, footers, components or global presets to style
one event. Reusing an existing preset is acceptable only after checking its
actual appearance. The source workflow encountered a white-background button
preset that looked like an ordinary link; use local native button styling if
needed and check the rendered result.

## Version-aware editing

Inspect the installed Divi version and a representative native saved layout.
Divi 5.17.0, observed in the source workflow, stored native block comments such as
`<!-- wp:divi/section ... -->`, not Divi 4 shortcode layouts. Do not wrap a large
HTML document in a Code/Text module and call that native editing. Do not change
the theme or migrate unrelated pages merely to use a familiar format.

On the browser route, open **Use the Divi Builder / Edit With Divi** to build
or adapt native modules. In the observed Divi 5 interface,
double-clicking a Text module opened **Content → Text → Body** with a visual
rich-text editor. Demonstrate this on a saved, reopened representative module.

If an authorised tool can prepare native serialised blocks more reliably, base
their attributes on the installed version and existing native modules. Typical
observed locations were:

| Value | Divi 5 attribute path |
| --- | --- |
| Editor label | `module.meta.adminLabel.desktop.value` |
| Text rich text | `content.innerContent.desktop.value` |
| Heading text | `title.innerContent.desktop.value` |
| Heading level | `title.decoration.font.font.desktop.value.headingLevel` |
| Button label/link | `button.innerContent.desktop.value.text` / `linkUrl` / `linkTarget` |
| Native background | `module.decoration.background.desktop.value.color` |
| Button background | `button.decoration.background.desktop.value.color` |

Use the live module schema for rows/columns, responsive breakpoints and local
button typography/spacing. Preserve proper JSON escaping within block comments.
Neither a generic post-content API write nor a builder flag alone proves that
Divi can reopen or edit the result.

### Observed Divi 5 editor import route

Use this only after confirming the version, public editor API and exact target
in the active browser. It is an illustrative in-editor JavaScript procedure,
not a standalone CLI or permission to execute against a different event.

The app iframe was named `et-vb-app-frame`. Inside that iframe, the installed
editor exposed `window.divi`. Given the **current event ID** as `expectedPostId`
and the prepared native block string as `serialized`:

```javascript
const d = window.divi;
const editor = d.data.select('divi/edit-post');
const active = editor.getActiveContentId();
const actualPostId = d.data.select('divi/settings').getSetting(['post', 'id']);
if (String(actualPostId) !== String(expectedPostId) ||
    active.kind !== 'layout' || active.layout !== 'postContent') {
  throw new Error('Wrong event or active layout; do not import');
}
const before = editor.getContent(); // retain privately for this unsaved session
const parsed = d.editPost.parseSerializedPostIntoFlatModuleObject(serialized);
d.data.dispatch('divi/edit-post').setContentById(active, parsed, true);
```

This stages **only the event's `postContent`**. Inspect the parsed module tree
and rendered layout before pressing the parent editor's native **Save** button.
Do not import into a global header/footer/body-template store. If the live API
differs, stop using this route and continue with the native UI. Do not guess its
new method names or bypass the editor by writing arbitrary theme metadata.

This snippet describes the browser work from the source task. The task-specific
serialised event payload and private backup are deliberately not templates or
bundled executables. Native editor operations have no standalone Python
equivalent in this package.

## Save and persistence checks

In the visual builder, use its native **Save** button. After any save,
independently read the event body and metadata. In the observed Divi 5 save,
native blocks persisted and
`_et_pb_use_builder` / `_et_pb_use_divi_5` were `on`. Treat these as version-specific
checks, not flags to force blindly. Reopen the builder and verify the intended
module labels/content and an editable text field. The public page must also
render the new layout.

Avoid running an unrelated Classic Editor “Update” over newly saved Divi content.
The source task showed why direct HTML was fragile: the classic editor changed
embedded styles/markup and made human maintenance poor. On any save, compare
unrelated body data, custom CSS, event facts, ticket associations and SEO with
the baseline. Correct a scoped unintended change; do not restore an entire
commerce database or overwrite concurrent edits.

If the visual builder initially appears blank, check frames/loading and the
selected URL before declaring it unsupported. Retry a read or reload once only
when there are no unsaved changes to lose. Follow the browser skill's ownership
and recovery rules; retain the editor/output tabs and close only task scratch
tabs at completion.
