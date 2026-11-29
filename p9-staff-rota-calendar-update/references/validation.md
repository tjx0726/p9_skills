# Validation and test limits

Maintainer record, authored for the request dated 28 November 2026. Runtime
instructions do not require the original chats, memory files or event streams.

## Evidence used

- Read the live referenced `Create A Skill` chat
  (`01a203af-5646-7b50-9c7e-9b14a222ba32`) to establish its P9 Skills project and
  distinguish prior one-off commit/push authorisations from this creation task.
  Read current repository AGENTS, authoring skill, guide, checklist and template.
  The current catalog had no overlapping rota or Calendar foundation.
- Read the supplied `2026-11-28T12-00-00-btbr-6h-memory-summary.md`, its cited
  short summaries, and scanned the 12 cited raw `events.jsonl` segments for rota
  evidence. Relevant raw observations: `16-40-00Z` record 55 shows the user's
  handwritten-rota/calendar/unique-colour request; `17-30-00Z` records 55–70 show
  date corrections and explicit inclusion of originally off staff;
  `17-40-00Z` records 139–246 and `17-50-00Z` record 24 show the request to retain
  titles while using actual times; `17-50-00Z` record 104 exposes the returned
  `Invalid start time` payload. All segment timestamps are 28 November 2026 UTC.
- Separate observed user instructions, editable drafts, saved Calendar UI and
  assistant progress reports. The recording did not prove eventual completion
  of the conversion. Historical totals and holiday arrangements were not made
  runtime defaults. Raw recordings/private rota snapshots are not bundled.
- The supplied Store Management instructions provide dated calendar IDs, colour
  hints, name alias and recurrence/notification safeguards. Those hints were not
  checked against production in this creation task and require live validation.
- Read the official [event resource](https://developers.google.com/workspace/calendar/api/v3/reference/events)
  and [recurrence guide](https://developers.google.com/workspace/calendar/api/guides/recurringevents)
  for event representations, exclusive end, occurrence identities and exceptions.

## Package and review checklist

| P9 checklist item | Review/result |
| --- | --- |
| Metadata correctness | Matching `p9-` folder/name; English-first description with Chinese terms; quoted Codex UI fields; no invocation restriction. Structural validator results recorded below. |
| Chinese/English discovery | Both natural prompts and boundaries provided in `tests/scenarios.json`; actual host selection **Unverified**. |
| Instruction clarity and workflow determinism | Source → complete snapshot → bounded plan → checkpointed writes → independent readback. Missing/uncertain inputs pause only dependent actions; retries have stopping conditions. |
| Weak-model compatibility | Direct branches and examples reviewed; weakest-target fresh-session run **Not run**. No model compatibility claim. |
| Context efficiency | Focused entry point; configuration and reconciliation details are bundled references; this record is maintainer-only. |
| Output-language behaviour | English/Chinese defaults and both overrides specified; actual fresh-session behavioural tests **Not run**. |
| Output and verification | Exact row comparison, time/colour/multiplicity checks, provider IDs, protected snapshots and explicit source/visual/metadata checks. Offline result is not live proof. |
| Error handling | Missing source/access, unsupported conversion, timeout, 403, 410 and rate limits have documented fallback/stop conditions. Synthetic checker failures exercised below; connector/browser recovery **Not run**. |
| Skill dependencies | No overlapping foundation. Optional reader/browser/Drive skills declared with input/result/fallback; Drive governance required only for requested cloud filing. No sibling filesystem imports. Actual host dependency loading **Unverified**. |
| Runtime configuration | Only three named non-secret account/calendar settings, runtime before config before dated hints; no secret/local-file fallback. Denial does not permit a bypass. Runtime precedence behavioural case supplied, **Not run**. |
| Setup guidance | Plain secure-reconnect guidance; no passwords, keys or tokens requested. Live connection setup **Not run**. |
| Security | Fixtures are synthetic. No raw HR records, passwords/tokens or embedded external authority. Live writes/notifications not performed in creation. |
| Package boundaries | Single root package; own resources and relative links verified from an isolated copy. No dependence on the source checkout or repository `.agents/` at runtime. |
| Documentation completeness | README catalog row, helper schema/commands/exit codes, examples and test limits supplied. New invocation; no migration or existing contract changed. |
| Cross-model testing | **Not run**. No advertised host/model compatibility, automatic discovery or live end-to-end support claim. |

## Executed checks

The offline suite ran with Python 3.15.0 and standard-library timezone data:
**21 tests passed**. Coverage includes valid cross-store split/WFH rows, missing
segments, duplicate active records versus pagination duplication, equal totals
with wrong colour, wrong title/minutes/store, closure extras, date scope,
incomplete reads, unmapped events, protection changes, exclusive all-day ends,
naive/summer/DST-gap timestamps, Stephen/Steven identity, colour collisions and
CLI exit codes 0/1/2. The synthetic example matches three supplied rows.

The declared Python 3.9 minimum follows the standard-library `zoneinfo` and syntax
requirements; Python 3.9 itself was not executed. There is no network executor.
The ten behavioural scenario groups are test specifications, not passing model
runs. Fresh-host discovery, language behaviour, denied-access recovery, production
calendar metadata/edits, browser rendering and cross-model tests remain
**Unverified / Not run**.

Structural checks **Pass**: the Codex quick validator reports `Skill is valid!`;
PyYAML 6.0.4 parses both metadata files; the name/description/UI limits and three
local Markdown links pass. An isolated nine-file copy contains no symlinks and
requires no checkout resources. Both literal helper commands were run from that
copy in fresh `/bin/bash --noprofile --norc` shells and exited 0, including all
21 tests. The README change was rebased onto the latest source to retain a
concurrent update to another catalog entry.

The source package and its README catalog change are the deliverables;
committing, pushing or global installation are separate actions. Production
calendars were not modified.
