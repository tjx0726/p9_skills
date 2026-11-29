# P9 team instructions

This folder distributes [AGENTS.md.template](./AGENTS.md.template), a summary of P9 Store Operations guidance for purchasing, deliveries, stock, handovers, preorders, events and related calendar and Drive work. It contains reusable operating rules, prepared from the Store Operations instructions dated 28 November 2026. Review which rules apply before installation; keep private account mappings, project-specific commands, paths and settings in the target project's authorised configuration.

The source repository is publicly accessible. The template excludes private account identifiers, personal details, local machine paths and internal chat links. It records operating conventions, not live orders, stock, deadlines or permission to perform a business action.

| File | Purpose |
| --- | --- |
| `AGENTS.md.template` | Reusable P9 Store Operations rules to review, merge and install as `AGENTS.md`. |
| `README.md` | Installation, update and verification instructions. |

The `.template` suffix keeps the source separate from standard `AGENTS.md` discovery. This folder is independently copyable; it has no required files in the source repository's root or `.agents/` directory.

## Get the template

Copy this complete folder from an existing source checkout. To retrieve it in a fresh sparse checkout, use an account with repository access:

```sh
git clone --filter=blob:none --sparse https://github.com/tjx0726/p9_skills.git p9-team-instructions-source
git -C p9-team-instructions-source sparse-checkout set team-instructions
```

Use `team-instructions/AGENTS.md.template` as the source. The checkout also contains a root `AGENTS.md` for maintaining the P9 Skills repository.

## Install in a project

1. Review the supplied Store Operations rules and keep those applicable to the target project. Verify the current business conventions and locally configured account mappings, skills and tools; storing a rule in the template does not provide credentials or authorisation for a task.
2. Locate the target project's root and inspect any existing `AGENTS.md`. Back up an existing file before editing it.
3. If no `AGENTS.md` exists, save the completed template there under that exact name. Otherwise, merge the shared rules into the existing file, preserving project-specific instructions. Resolve conflicting rules explicitly and keep one authoritative version of each rule in the result.
4. Record the source repository's Git revision in the installation notes or project commit so future updates have a comparison point.
5. Start a fresh agent session in the target project and check which instruction files it loaded. Confirm the intended team and project rules are present. Check any `AGENTS.override.md` if the expected rules are missing.

For Codex, project guidance is discovered along the path from the project root to the current working directory. See the [official AGENTS.md guide](https://learn.chatgpt.com/docs/agent-configuration/agents-md). For other agent hosts, check their supported instruction filenames and loading behaviour before installing.

## Optional personal Codex installation

To apply the completed guidance across one person's Codex projects, use `AGENTS.md` in that person's Codex home directory, which defaults to `~/.codex`. If `CODEX_HOME` is configured, use that directory instead. Back up and merge any existing file, record the source revision, then start a fresh session and verify the active instructions. A global `AGENTS.override.md` can take precedence over this file.

Use this option only for rules intended for all of that person's Codex projects. Each team member installs their own copy; storing the template in this repository does not configure other people's environments. See the [official guidance on global instructions](https://learn.chatgpt.com/docs/agent-configuration/agents-md#create-global-guidance).

## Update an installed copy

1. Save any edits in the source checkout, then run `git pull --ff-only` there. If Git cannot fast-forward, resolve the local checkout state before continuing.
2. Review changes to this folder since the recorded source revision. Compare the previous template, the updated template and the installed `AGENTS.md` to identify shared changes and local customisations.
3. Back up the installed file and merge the relevant shared changes. Preserve project-specific or personal rules, resolve conflicts, and verify local settings before using the result.
4. Record the new source revision and repeat the fresh-session verification from installation.

Installed files are separate copies. Pulling this repository does not update them automatically. Propose changes to shared team rules in the source template through the team's normal review process; keep changes that apply to only one project in that project's instructions.
