# Running the access check

## Setup

For a routine login check, open the intended organiser tab in the authorised browser. Tell the agent the game and branch. An existing-session read needs no password or local private file. Install the `tabbit` skill and its stable launcher if the operator uses Tabbit. Follow that skill's rules for selecting a browser instance, claiming a tab, recovery and finishing the task. On macOS the launcher is `~/.local/bin/tabbit-cli`. The helper claims the selected tab briefly, reads it, and releases it.

For event registration or changes, use the authorised browser and the platform's native form as described in the selected procedure. The access helper reads existing sessions and closes its fresh login context after verification.

If the operator asks to verify credentials from scratch, use the supported provider's official sign-in page. The headless runner uses Python 3.10+ with Playwright, Chromium and optional python-dotenv for a private file. Install in a virtual environment outside this skill. From the skill folder, using the environment's Python:

```sh
python -m pip install -r requirements.txt
python -m playwright install chromium
```

If the host already manages Chrome or Edge, `--channel chrome` or `--channel msedge` selects that installed Playwright channel. Provider acceptance can differ by browser and runtime. The verified browser here was Playwright's headless Chromium on macOS. A missing browser returns `browser_could_not_start`.

## Configuration

Each provider note lists the settings it uses. The agent first checks the exact runtime variable names, then asks the host's authorised secrets manager or account connection for missing fields. Bind authorised secret values privately for this process. Only after the host reports that no binding is available may the agent use an operator-authorised file. Access denial or credential rejection ends that attempt. Do not try another source to override it. A pre-existing browser session can independently prove current access when that is part of the request.

The optional `--env-file` accepts an explicit path to a private file such as the current project's `.env`. The runner reads only the selected platform's named entries, one assignment per line, with optional dotenv quoting. It preserves literal dollar signs, does no shell evaluation and gives runtime values precedence. If a required value is missing, report its **name** and ask for the portal connection to be configured privately. The FAB division and Riftbound organisation require a configured target URL. Other entry URLs have official defaults. If the target branch is ambiguous, ask which branch the operator means.

## Commands

Run from the skill folder, or call the script by its full path from the project containing the private file. Replace the example file path and tab ID with the ones authorised for this task.

```sh
python scripts/event_access.py --help
python scripts/event_access.py session bandai --tab 12345
python scripts/event_access.py open konami
python scripts/event_access.py login konami --env-file /path/to/private/.env
python scripts/event_access.py login wizards --expected-store 'P9 Card Game Bow London'
python scripts/event_access.py login fab --gem-profile 2 --env-file /path/to/private/.env
```

- `session` inspects one selected Tabbit tab in place. Use the provider's steps to open a different view first if needed. The command returns the current evidence and does not change filters or stores. Use the stable launcher's diagnosis to obtain the tab ID locally. Keep the tab inventory private. A changed tab, unexpected host or unavailable task returns an unverified result. Refresh the inventory, reclaim the correct available tab and release it after the read.
- `open` starts a fresh browser, opens the official entry and reports the sign-in or landing view. An exit code of zero here means the navigation completed. An account can still be signed out.
- `login` uses a fresh context and makes at most one form submission per provider sign-in stage. It closes that context after verification. No session material is saved. `--expected-store` is an exact displayed-name check. It also selects that store on EventLink. A missing match returns `storeCheck: unverified`. `--gem-profile 2` selects the second configured GEM URL. Use `session` for the operator's interactive Riot login.
- The Python entry point orchestrates each mode. `scripts/login_flows.py` implements the provider UI steps. `scripts/read_page.js` implements the shared read-only DOM checks. Both Python Playwright and Tabbit evaluate this same JavaScript function in the current page. No separate Node installation is needed for the Python mode.

The output is one JSON object with `platform`, `method`, `login`, `view` and `stores` when known. Results may include a visible row count, game labels or sample tournament IDs. Arrays may be empty. Omitted counts mean the count is unknown. For example, `"login":"authenticated","view":"personal_account","stores":[]` confirms personal access only. `"view":"browser_check"` identifies a provider challenge. `"view":"interactive_riot_sign_in_required"` directs the operator to the visible browser. Check the selected date and event scope before interpreting any count as a total.

A `login` or `session` result exits 0 on verified access and 2 when verification is incomplete. A safe failure detail can identify the last incomplete UI step. On a human challenge, use the existing visible session or let the operator finish the challenge once. On a rejected login, identify the provider and ask the operator to update its connection privately. On a changed page, inspect the normal UI before updating selectors. All commands keep secrets out of their result. Do not enable browser traces, authentication screenshots or API debug logs.

## Offline verification

Run from a standalone copy of the complete package:

```sh
python -m unittest discover -s tests -v
```

Tests use synthetic credentials and intercepted browser pages. They exercise the same Python and JavaScript shipped to operators, including sign-in evidence, expected-store mismatches, empty/loading lists, missing settings and the scope of KCGN acceptance. Browser tests require the installed Playwright Chromium binary.
