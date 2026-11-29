# Runtime and targets

Read before accessing calendars. These are configuration hints, not permission
or proof of current account state. Do not create replacement calendars when an
existing target is unavailable.

## Settings and account connection

Current explicit user choices take precedence. Otherwise check only the named
non-secret setting: environment variable, then the same entry in the host's
authorised settings/vault/account configuration, then the hint below. No local
`.env`, password, API-key or token-file fallback is declared. A denied or rejected
connection goes to the approved reconnect route; switching interfaces must not
bypass an account or calendar permission denial.

| Optional setting | Purpose and fallback hint supplied on 28 November 2026 |
| --- | --- |
| `P9_ROTA_GOOGLE_ACCOUNT` | P9 Google Calendar account; normally `admin@p9card.games`. Verify the connected identity and the user's selected account. |
| `P9_ROTA_CW_CALENDAR_ID` | Existing `Shift - CW`, Canary Wharf: `6bc25a081b293b083dcacdb2e0886847854bc34d56164d3ac8245d2ad83867ce@group.calendar.google.com`. |
| `P9_ROTA_RR_CALENDAR_ID` | Existing `Shift - RR`, Roman Road/Bow: `dbd617272ab2307e336b8f5adc44339620befdd220930154c0265d777d5b5245@group.calendar.google.com`. |

Use `Europe/London` business dates and date-specific UTC offsets. Verify calendar
timezone and access through live metadata. If hints fail, discover visible
calendars and match name/store/ownership; ask only if the target is still
ambiguous. Never guess an ID from its name.

For missing access, explain the affected action and use the host's secure Google
Calendar connection settings or ask the P9 access administrator to enable the
selected calendar. Do not request passwords, tokens or keys in chat. Source
transcription and a clearly labelled plan can continue without live access.

## Colour and employee identity

Read existing events and the current event-colour palette, resolving actual
`color_id` values to colours. If the current API exposes event labels instead,
resolve the field that controls the displayed colour; do not assume a legacy
palette ID wins. Calendar-default colour alone is not a personal colour
assignment. Inspect both stores and reconcile conflicts before writes.

The supplied 28 November 2026 baseline was Gabriel `#616161`, El `#8e24aa`,
Serena `#e67c73`, Sara `#d50000`, Steven `#c0ca33`, Tony `#009688`. This is a
dated starting point, not a fixed staff roster. Revalidate it; a current explicit
change takes precedence. Preserve a consistent live mapping. Resolve conflicting
assignments or a new employee using unused palette colours and current source
context; ask if the intended mapping cannot be established. Record the resolved
mapping once in the task manifest.

Normalise `Stephen` to `Steven` for this P9 employee. Keep both spellings in the
search/reconciliation input. Do not merge other identities by approximate name.

## Capabilities and optional skills

Use the host's available-skill discovery or its installed `SKILL.md` to load
assisting skills before the segment needing them. Do not rely on a sibling path
in the source repository. There is no required sibling P9 skill.

- **Calendar:** connected Google Calendar tools/API, including complete reads,
  recurrence scope and persisted event readback. Discover schemas rather than
  assuming a historical tool name or accepted timestamp format. A browser may
  supply missing fields, not bypass permissions. Without authorised reads/writes,
  retain a plan and pause the affected live action.
- **Browser:** `tabbit` where installed/configured; give it the exact calendar or
  event URL and expect observed saved fields and task cleanup. Load its current
  skill, use the stable launcher and observed instance/tab ownership, follow
  recovery, and retain the useful result tab. In the P9 maintainer environment
  the launcher is `/Users/tony/.local/bin/tabbit-cli`; on another host use its
  configured path. Honour explicit browser/profile/tab selections. If Tabbit is
  unavailable, follow its recovery first when applicable, then use an authorised
  host browser and briefly explain the limitation. No browser means visual
  verification remains unverified.
- **Image/PDF:** native image viewing for handwritten sources; optional `pdf:pdf`
  for a PDF rota, receiving the source and returning readable rendered pages.
  If absent use an authorised reader. OCR alone does not settle ambiguous marks.
- **Drive:** optional `google-drive:google-drive` only to locate/read a source
  held there. Pass its file link/context and expect original content plus ID.
  Supplied local images do not require Drive. If asked to file audit outputs in
  Drive, load the separately installed `p9-drive-governance` for that segment;
  otherwise retain them locally. No automatic uploads or sharing changes.
- **Offline checker:** Python 3.9+ standard library and IANA `Europe/London`
  timezone data. No network, Calendar token or package installation is needed.
  If unavailable, compare the same fields manually and record that limitation.
