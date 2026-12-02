#!/usr/bin/env python3
"""Open, sign in to, or inspect one P9 tournament organizer portal."""
import argparse
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import uuid
from urllib.parse import urlsplit

from login_flows import FLOWS, StopFlow

HERE = Path(__file__).resolve().parent
READER = (HERE / "read_page.js").read_text(encoding="utf-8")
# Names, paths and provider-owned origins. Organization-specific targets come from configuration.
PORTALS = {
    "konami": ("kcgn", "shp.cardgame-network.konami.net", "/mt/"),
    "wizards": ("wotc", "eventlink.wizards.com", "/"),
    "fab": ("fab_gem", "gem.fabtcg.com", None),
    "fanfinity": ("fanfinity_store_dashboard", "stores.fanfinity.agency", "/dashboard"),
    "bandai": ("bandai_namco", "distributor.bandai-tcg-plus.com", "/"),
    "riftbound": ("riftbound_gaming_network", "rgn.playriftbound.com", None),
    "elestrals": ("elestrals", "play.elestrals.com", "/"),
}


def key_names(platform, profile, login):
    prefix, _, _ = PORTALS[platform]
    keys = {"entry": prefix + ("_url2" if platform == "fab" and profile == 2 else "_url")}
    if login:
        keys.update(user=prefix + ("_id" if platform == "konami" else "_username"),
                    password=prefix + "_password")
        if platform == "konami":
            keys["region"] = "kcgn_nationGroupCode"
    return keys


def settings(names, env_file):
    values = {key: os.environ[key] for key in names.values() if key in os.environ}
    missing = set(names.values()) - values.keys()
    if env_file and missing:
        try:
            from dotenv import dotenv_values
        except ImportError:
            raise StopFlow("install_python_dotenv_for_private_file") from None
        try:
            with Path(env_file).open(encoding="utf-8-sig") as stream:
                selected = []
                for line in stream:
                    match = re.match(r"^\s*(?:export\s+)?([A-Za-z_]\w*)\s*=", line)
                    if match and match[1] in missing:
                        selected.append(line)
        except OSError:
            raise StopFlow("private_configuration_unavailable") from None
        values.update(dotenv_values(stream=io.StringIO("".join(selected)), interpolate=False))
    return {role: values.get(key) for role, key in names.items()}


def entry_url(platform, configured):
    _, host, path = PORTALS[platform]
    if not configured and path is None:
        raise StopFlow("store_entry_url_required")
    entry = configured or ("https://" + host + path)
    try:
        parsed = urlsplit(entry)
        valid = parsed.scheme == "https" and parsed.netloc == host and not parsed.username
    except ValueError:
        valid = False
    if not valid:
        raise StopFlow("unrecognised_entry_origin")
    if platform == "fab" and not re.fullmatch(r"/store/[\w-]+/", parsed.path):
        raise StopFlow("configured_store_profile_required")
    if platform == "riftbound" and not re.fullmatch(r"/[\w-]+/org/[\w-]+/events/?", parsed.path):
        raise StopFlow("configured_organization_events_url_required")
    return entry


def tabbit_result(tab_id, platform):
    if sys.platform == "win32":
        launcher = str(Path(os.environ["LOCALAPPDATA"]) / "Tabbit/LocalAgent/bin/tabbit-cli.exe")
    else:
        launcher = str(Path.home() / ".local/bin/tabbit-cli")
    if not Path(launcher).is_file():
        raise StopFlow("tabbit_launcher_unavailable")
    task = "P9 tournament read " + uuid.uuid4().hex[:10]
    env = {k: v for k, v in os.environ.items()
           if not k.endswith(("_username", "_password"))
           and not any(k.startswith(prefix + "_") for prefix, _, _ in PORTALS.values())}
    diag = subprocess.run([launcher, "diagnose"], capture_output=True, text=True, env=env)
    try:
        if diag.returncode or not json.loads(diag.stdout).get("ok"):
            raise StopFlow("tabbit_diagnose_failed")
    except ValueError:
        raise StopFlow("tabbit_diagnose_failed") from None
    pin = re.search(r"TABBIT_PLAYWRIGHT_INSTANCE=([A-F0-9]{16})\b", diag.stderr)
    if pin:
        env.setdefault("TABBIT_PLAYWRIGHT_INSTANCE", pin[1])
    if sys.platform in ("darwin", "win32") and not env.get("TABBIT_PLAYWRIGHT_INSTANCE"):
        raise StopFlow("select_tabbit_instance")
    host = PORTALS[platform][1]
    program = "if (new URL(page.url()).origin !== " + json.dumps("https://" + host) + \
              ") return {login:'unverified',view:'wrong_tab'};\n" + READER + \
              "\nreturn await page.evaluate(readTournamentPage);"
    command = [launcher, "nodejs", "--task", task, "--claim", "tab:" + str(tab_id)]
    try:
        run = subprocess.run(command, input=program, capture_output=True, text=True, env=env)
        value = json.loads(run.stdout or "{}").get("result", {}).get("value")
        if run.returncode or not isinstance(value, dict):
            raise StopFlow("tabbit_read_unavailable")
        if value.get("view") != "wrong_tab" and value.get("host") != host:
            raise StopFlow("selected_tab_changed")
        return value
    finally:
        subprocess.run([launcher, "finish", "--task", task], capture_output=True, env=env)


def observe(page):
    return page.evaluate("(" + READER + ")")


def wait_for_proof(page, seconds):
    end = time.monotonic() + seconds
    while True:
        try:
            result = observe(page)
        except Exception:
            result = {"login": "unverified", "view": "transition", "stores": []}
        if ((result["login"] == "authenticated" and result["view"] != "event_list_loading") or result["view"] in
                ("agreement_required", "browser_check", "verification_required")
                or time.monotonic() >= end):
            return result
        page.wait_for_timeout(250)


def headless(args, config, entry):
    try:
        from playwright.sync_api import Error as BrowserError, sync_playwright
    except ImportError:
        raise StopFlow("install_python_playwright") from None
    # Driver API debug logs can include form input.
    for key in ("DEBUG", "PWDEBUG"):
        os.environ.pop(key, None)
    with sync_playwright() as pw:
        try:
            browser = pw.chromium.launch(headless=True, channel=args.channel)
        except BrowserError:
            raise StopFlow("browser_could_not_start") from None
        try:
            context = browser.new_context(locale="en-GB", timezone_id="Europe/London", accept_downloads=False)
            page = context.new_page()
            page.set_default_timeout(12000)
            response = page.goto(entry, wait_until="domcontentloaded", timeout=30000)
            if response and response.status >= 400:
                raise StopFlow("entry_http_" + str(response.status))
            if args.mode == "open":
                return wait_for_proof(page, 3)
            try:
                config["expected_store"] = args.expected_store
                notes = FLOWS[args.platform](page, config, entry) or {}
            except BrowserError as error:
                snapshot = wait_for_proof(page, 2)
                snapshot["detail"] = "workflow_step_incomplete"
                # Report the source line only. Locator errors may contain passwords or SSO URLs.
                import traceback
                frame = next((f for f in reversed(traceback.extract_tb(error.__traceback__))
                              if Path(f.filename).name == "login_flows.py"), None)
                if frame:
                    snapshot["step"] = f"{frame.name}:{frame.lineno}"
                return snapshot
            result = wait_for_proof(page, 14)
            if result["login"] == "authenticated" and result.get("host") != PORTALS[args.platform][1]:
                raise StopFlow("unexpected_authenticated_origin")
            return {**result, **notes}
        except BrowserError:
            raise StopFlow("browser_or_navigation_error") from None
        finally:
            browser.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["session", "open", "login"])
    parser.add_argument("platform", choices=PORTALS)
    parser.add_argument("--tab", type=int, help="Tabbit tab from diagnose, for session mode")
    parser.add_argument("--env-file", type=Path, help="Authorized private single-line dotenv file")
    parser.add_argument("--gem-profile", type=int, choices=[1, 2], default=1)
    parser.add_argument("--channel", choices=["chrome", "msedge"], help="Installed Chromium channel")
    parser.add_argument("--expected-store", help="Exact displayed store name to verify")
    args = parser.parse_args()
    if (args.mode == "session") != (args.tab is not None):
        parser.error("session mode requires --tab; headless modes do not use a Tabbit tab")
    if args.platform != "fab" and args.gem_profile != 1:
        parser.error("--gem-profile 2 is only for FAB GEM")
    try:
        if args.mode == "session":
            result = tabbit_result(args.tab, args.platform)
        elif args.mode == "login" and args.platform == "riftbound":
            raise StopFlow("interactive_riot_sign_in_required")
        else:
            names = key_names(args.platform, args.gem_profile, args.mode == "login")
            config = settings(names, args.env_file)
            entry = entry_url(args.platform, config["entry"])
            absent = [name for role, name in names.items() if role != "entry" and not config[role]]
            if absent:
                raise StopFlow("missing_settings " + ", ".join(absent))
            result = headless(args, config, entry)
        if args.expected_store and args.expected_store not in result.get("stores", []):
            result["storeCheck"] = "unverified"
            code = 2
        else:
            complete = (result.get("login") == "authenticated" and not result.get("detail")
                        and result.get("view") != "event_list_loading")
            code = 0 if complete or args.mode == "open" else 2
    except (StopFlow, FileNotFoundError, OSError, ValueError) as exc:
        detail = str(exc) if isinstance(exc, StopFlow) else "local_dependency_or_configuration_error"
        result = {"login": "unverified", "view": detail, "stores": []}
        code = 2
    print(json.dumps({"platform": args.platform, "method": args.mode, **result}, ensure_ascii=False))
    return code


if __name__ == "__main__":
    sys.exit(main())
