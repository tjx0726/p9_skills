# P9 Skills

This is the P9 team's shared repository for Agent Skills and team instructions. Each shared skill has its own folder at the repository root, with a name that starts with `p9-`. Its `SKILL.md` is the entry point and the same folder contains its supporting files. The separate [team instructions](#team-instructions) template summarises Store Operations guidance for reuse in relevant projects.

## Get one skill

1. Find the skill in the [Skill Catalog](#skill-catalog). Check the tasks and dependencies for the skill you want.
2. Copy the complete `<skill-name>/` folder from the root of an existing checkout. If you need a fresh checkout, use Git sparse checkout to retrieve that folder and the top-level files. Set `skill_name` to the exact folder name from the catalog and use an account with repository access.

   ```sh
   skill_name='REPLACE_WITH_CATALOG_NAME'
   git clone --filter=blob:none --sparse https://github.com/tjx0726/p9_skills.git p9-skills-source
   git -C p9-skills-source sparse-checkout set "$skill_name"
   ```

## Install the skill

Choose a location for your local agent host. Project paths are relative to the project where you will run the skill. Copy only the complete selected skill folder into the chosen location so that `SKILL.md` is at `<location>/<skill-name>/SKILL.md`. Agents using the skill start with that file and follow its bundled references as needed.

| Local agent host | Personal location | Project location relative to the project root | Official instructions |
| --- | --- | --- | --- |
| Codex | `~/.agents/skills/` | `.agents/skills/` | [Codex skills](https://learn.chatgpt.com/docs/build-skills) |
| Claude Code | `~/.claude/skills/` | `.claude/skills/` | [Claude Code skills](https://code.claude.com/docs/en/skills) |

If the catalog lists another skill as required, install that skill's folder in the same host as well. Check the host's skill list and try an example request from `SKILL.md`. If the skill does not appear, check the path and follow the host's instructions to reload or restart. For other agents, check the host's own installation and invocation instructions and the skill's tested requirements.

Skills use access the team has already set up where available. If something is missing, the agent explains what it needs and how to connect an account or ask your P9 contact for help. Keep passwords and access keys out of chat.

## Update a skill

Update the source checkout with `git pull --ff-only` and review the change notes for dependency or behaviour changes. Save any local edits you need, then replace the installed folder with the complete updated folder so removed files are cleared. Confirm that the host loads the updated skill and run an example request again. Record the Git revision if you need to reproduce the installation.

## Team instructions

The [team instructions package](./team-instructions/README.md) contains [AGENTS.md.template](./team-instructions/AGENTS.md.template), a summary of P9 Store Operations rules covering collaboration, authorisation, purchasing, deliveries, stock, handovers, preorders, events and related rota and Drive work. It is a separate distributable resource. The root [AGENTS.md](./AGENTS.md) governs maintenance of this repository; use the template when preparing guidance for another project. Keep private account mappings and local setup in the target project's authorised configuration.

### Install team instructions

1. Get the complete `team-instructions/` folder. If using an existing sparse checkout, include it with `git sparse-checkout add team-instructions`. The [package guide](./team-instructions/README.md#get-the-template) also covers a fresh checkout.
2. Review which Store Operations rules apply, verify current conventions and local setup, and adapt the guidance to the target project. The template does not provide credentials or task-specific business authorisation.
3. Save the completed content as `AGENTS.md` in the target project's root. If the project already has that file, back it up and merge the shared rules while preserving project-specific instructions. Resolve conflicts explicitly before using the result.
4. Start a fresh session in the target project and confirm that the agent loads the intended instructions. Record the source Git revision in the installation notes or project commit. For optional personal Codex installation, see the [package guide](./team-instructions/README.md#optional-personal-codex-installation).

The `.template` suffix keeps the source separate from standard `AGENTS.md` discovery. Cloning this repository or installing one of its skills does not install the team instructions into another project.

### Update team instructions

Run `git pull --ff-only` in the source checkout, review changes to `team-instructions/`, and compare the updated template with the installed `AGENTS.md`. Merge relevant changes, keeping project-specific rules and resolving conflicts. Record the new source Git revision, then start a fresh session and verify the active instructions again. Pulling the source does not update installed copies automatically. See the [full update procedure](./team-instructions/README.md#update-an-installed-copy).

## Skill Catalog

Each entry links directly to the `SKILL.md` of a distributable folder at the repository root and identifies any dependencies.

| Skill Name | Purpose | Path | Supported Tasks | Dependencies | Maintenance Owner |
| --- | --- | --- | --- | --- | --- |
| p9-ebay-listing | Prepare, publish and revise P9 eBay UK listings. | [SKILL.md](./p9-ebay-listing/SKILL.md) | Sale units, P9 HTML, authorised images, location prefixes, fixed prices and Active checks (eBay 上架、库位编码、在售核验). | Live work requires Tabbit and seller access or an authorised alternative. Optional Gmail for supplier evidence and Python 3.9+ or Node.js 18+ for offline checks. | Unassigned |
| p9-event-management | Coordinate P9 event schedules across business and official records. | [SKILL.md](./p9-event-management/SKILL.md) | Date-bounded reconciliation of website events and tickets, Google Calendar, Slack MONTHLY EVENTS and official sanction records. Apply approved corrections and verify links in designated destinations (赛事统筹、月度活动对账、多平台同步、链接回写). | Required by surface: [p9-event-page](./p9-event-page/SKILL.md) and [p9-game-tournament-management](./p9-game-tournament-management/SKILL.md). Authorised Calendar, Slack and other destination access as needed. | Unassigned |
| p9-event-page | Create and update editable P9 website event pages from four source types. | [SKILL.md](./p9-event-page/SKILL.md) | Reconcile earlier P9 pages, Drive event sheets, prompts and external retailer listings; native Divi layout; Event Tickets and per-attendee fields; SEO; three required publication policy sections and the seven-day refund deadline; saved/public/mobile verification and scoped link writeback (赛事信息页、活动门票、Divi、报名字段、SEO). | WordPress MCP → configured SSH/WP-CLI → Tabbit or other authorised browser use. Native Divi and Event Tickets access as needed. Drive/Sheets source skills and conditional [p9-drive-governance](./p9-drive-governance/SKILL.md) for filing or ACL changes. Fresh-host and cross-model behavioural coverage unverified. | Unassigned |
| p9-game-tournament-management | Use each game’s official sanction system for verified organiser access, lookups and supported registration. | [SKILL.md](./p9-game-tournament-management/SKILL.md) | Login and event views for KCGN, EventLink, FAB GEM, Fanfinity, Bandai TCG+, Riftbound RGN and Elestrals. Fanfinity paid kit registration and EventLink scheduling with the official template matching the event type or an authorised Custom fallback, updates and saved-state verification (赛事平台登录、门店赛事查询、RCQ登记、添加赛事). | Authorised native browser for writes, normally the configured Tabbit skill and launcher. Python 3.10+ for access checks. Fresh headless checks use Playwright and Chromium. Private dotenv files optionally use python-dotenv. Authorised link writeback uses the workflow for each designated destination. No required sibling skill. | Unassigned |
| p9-staff-rota-calendar-update | Turn a handwritten P9 staff rota into checked, colour-coded CW and RR calendar shifts. | [SKILL.md](./p9-staff-rota-calendar-update/SKILL.md) | Bounded rota entry/replacement; latest corrections; staff colours; timed conversion; WFH, split shifts and recurrence protection; saved-state audit (手写排班、两店日历、人员颜色、班次核验). | Authorised P9 Google Calendar reads/writes and source image reading; configured browser (normally Tabbit) for unsupported fields/visual checks. Optional Python 3.9+ with timezone data for bundled offline checker; manual comparison fallback. Conditional PDF/Drive skills and Drive governance for requested cloud filing. See package for settings and unverified host/live coverage. | Unassigned |
| p9-drive-governance | Inventory P9 Drive, review filing proposals and retain searchable change records, output filing and the existing Drive Guide. | [SKILL.md](./p9-drive-governance/SKILL.md) | Bounded inventories; numbered review decisions; verified before/after history with search, filters and CSV; stage or formally file outputs; protect operational/personal boundaries; maintain one guide/major-change register (云盘盘点、归档审查、变更检索、文件归档、指南维护). | Authorised P9 Drive lifecycle/ACL reads and writes as scoped, or supplied snapshots for offline review. Native Google Sites editor for guide changes. Optional or host-required Google Drive/content skills and configured browser skill (normally Tabbit); package documents inputs, runtime settings and fallbacks. | Unassigned |
| p9-incoming-delivery-processing | Reconcile physical deliveries by supplier and maintain receipt/barcode records. | [SKILL.md](./p9-incoming-delivery-processing/SKILL.md) | Reconcile email/Drive originals and product levels; validate/convert ISBN-10/13 aliases; draft or record deliveries; amend original barcode records without new receipt (收货、到货登记、条码补录、ISBN换算). | Authorized Gmail, Google Drive or supplied originals; Slack send/edit as needed; native Google Sheets; image/PDF readers; Python 3 standard library for bundled ISBN helper or documented deterministic fallback. Optional host Google Drive, Google Sheets, PDF and Tabbit skills; browser visual check when available. See package for requirements and fallbacks. | Unassigned |
| p9-pospal-web | Shared PosPal foundation. Use P9 PosPal CLI first for every operation, including writes and readback. | [SKILL.md](./p9-pospal-web/SKILL.md) | Scoped product/price, inventory, sales, dashboard, purchase, flow, movement, member and store reports. Check member prices and promotions. Separately authorised catalog, variant, Normal price, immediate/scheduled price, purchase/receipt, transfer, member/Games and marketing operations with independent verification (银豹查询、查库存、门店售价、折扣促销、调价预览、商品建档、采购入库、调货、会员、营销). | [P9 PosPal CLI](./p9-pospal-web/references/p9-pospal-cli.md) (Python 3.10+, trusted runtime). [Local installation](./p9-pospal-web/references/p9-pospal-cli.md#local-installation) is optional but recommended. [Check for updates before every use](./p9-pospal-web/references/p9-pospal-cli.md#check-for-updates-before-every-use). Pixie/Dot uses Codex Cloud `p9_pospal`. Only for authorised gaps or CLI unavailability → bundled Python 3.10+ or Node.js 24+ helpers and verified same-origin APIs, then configured browser tools as needed. No sibling skill required. | Unassigned |
| p9-pospal-product-intake | Match a confirmed delivery to existing/new product identities and verify the all-store catalog. | [SKILL.md](./p9-pospal-product-intake/SKILL.md) | Scope/exclusion reconciliation; reuse versus alternate barcode/new specification/new product; packaging links using 新版组装拆分 for separately stocked boxes and packs; all-actual-store zero-stock catalog changes; SKU handoff (商品匹配、一品多码、多规格、全门店建档). | Requires installed [p9-pospal-web](./p9-pospal-web/SKILL.md) for backend work. Use P9 PosPal CLI first for every step, including catalog changes, packaging links and verification. Upstream [p9-incoming-delivery-processing](./p9-incoming-delivery-processing/SKILL.md) when reconciliation/identifier evidence is still needed; complete manifests or sufficient direct facts satisfy the prerequisite without republishing. Authorized original-document tools as needed. No purchase/receipt side effect. | Unassigned |
| p9-pospal-purchase-receiving | Prepare/create supplier purchases and verify full/partial receipt in the specified store. | [SKILL.md](./p9-pospal-purchase-receiving/SKILL.md) | Standalone mapped-SKU input or intake handoff; cost/paid/gift allocation; existing-order reconciliation; target-store receipt; uncertain-result recovery and line/ledger/stock proof (采购单、指定门店入库、部分收货、赠品、采购恢复). | Requires installed [p9-pospal-web](./p9-pospal-web/SKILL.md). Use P9 PosPal CLI first for every step, including creation, approval, receipt and reconciliation. Upstream [p9-incoming-delivery-processing](./p9-incoming-delivery-processing/SKILL.md) only when receipt evidence still needs reconciliation; complete supplied facts satisfy it. Product intake is not required for independently mapped input. Authorized Gmail/Drive or supplied originals for missing cost evidence. | Unassigned |

### PosPal access for all three workflows

**Local CLI installation is optional but recommended.** On a new local host, [download and install](./p9-pospal-web/references/p9-pospal-cli.md#local-installation) from the public [tjx0726/p9_pospal repository](https://github.com/tjx0726/p9_pospal) before first use where permitted. The installation guide uses Git, Python 3.10+ and pip in an isolated environment. PosPal access still requires separate private configuration.

**Before every use**, follow the [update check](./p9-pospal-web/references/p9-pospal-cli.md#check-for-updates-before-every-use). Compare the installed CLI or checkout with the latest public `main` commit, apply any update and verify the revision before invoking the CLI. Reuse a current installation. Never run a stale or unverified copy.

Use the [CLI guide](./p9-pospal-web/references/p9-pospal-cli.md) before bundled helpers, existing sessions, direct API or browser access. After verification, Pixie/Dot runs `./p9-pospal capabilities` at the root of the published Codex Cloud environment `p9_pospal` (`tjx0726/p9_pospal`, `main`). Trusted local agents use the same configured CLI. Keep the skill names and existing job formats. The external CLI uses its own configuration and flags. Do not copy credentials or install the CLI project inside a skill.

Check the installed capabilities and command help for **each operation**. Run the matching CLI command first, including newly supported actions. Only use `--web` for authorised real requests where supported, with London as default login and each requested `--store` explicit. `--demo` is synthetic. Production changes require separate authorisation and independent verification. A preview proves no change.

Use older routes only for a confirmed gap or unavailable CLI, within the same authorisation. Return to the CLI for the next step. Never bypass refusal or identity mismatch. Report partial results and hold dependent steps. Reconcile uncertain submissions before proceeding.

## Develop skills in this repository

Read [AGENTS.md](AGENTS.md) and use the [P9 Skill Authoring skill](.agents/skills/p9-skill-authoring/SKILL.md) for creating, updating or reviewing skills here. The authoring skill bundles the [development guide](.agents/skills/p9-skill-authoring/references/SKILL_AUTHORING_GUIDE.md), [review checklist](.agents/skills/p9-skill-authoring/references/SKILL_REVIEW_CHECKLIST.md) and [starter template](.agents/skills/p9-skill-authoring/assets/SKILL.template.md). Keep each new distributable skill in its own root directory and update the catalog as part of the change. For bundled helpers, follow the guide's [reusable script rules](.agents/skills/p9-skill-authoring/references/SKILL_AUTHORING_GUIDE.md#reusable-scripts).
