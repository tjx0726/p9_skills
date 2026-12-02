"""Normal sign-in controls for one selected organizer portal."""
import re
from urllib.parse import urlsplit


class StopFlow(Exception):
    """Stable result label, without provider input or an authentication URL."""


def require_origin(page, host):
    url = urlsplit(page.url)
    if (url.scheme, url.netloc) != ("https", host):
        raise StopFlow("unexpected_sign_in_origin")


def wait_origin(page, host):
    page.wait_for_url(re.compile(r"^https://" + re.escape(host) + r"(?:/|$)"))
    require_origin(page, host)


def fill_pair(page, host, user_field, password_field, credentials):
    user_field.wait_for()
    require_origin(page, host)
    user_field.fill(credentials["user"])
    password_field.wait_for()
    require_origin(page, host)
    password_field.fill(credentials["password"])


def konami(page, credentials, entry):
    from playwright.sync_api import TimeoutError as BrowserTimeout
    host = "shp.cardgame-network.konami.net"
    require_origin(page, host)
    region = page.get_by_role("combobox")
    options = region.locator("option").evaluate_all(
        "options => options.map(o => ({value:o.value,label:o.textContent.trim()}))"
    )
    matching = [o["value"] for o in options if credentials["region"] in (o["value"], o["label"])]
    if len(matching) != 1:
        raise StopFlow("region_does_not_match_a_single_option")
    region.select_option(value=matching[0])
    fill_pair(page, host, page.get_by_role("textbox", name="ID", exact=True),
              page.get_by_role("textbox", name="Password", exact=True), credentials)
    require_origin(page, host)
    page.get_by_role("button", name="Agree to Terms of Use and log in.", exact=True).click()
    # The P9 operator authorizes this recurring gate on the KCGN shop sign-in flow.
    page.wait_for_function("""() => /Logged In/.test(document.body.innerText) ||
        (/Data Processing Agreement/i.test(document.body.innerText) &&
         [...document.querySelectorAll('a,button')].some(e => e.innerText.trim() === 'Accept All'))""")
    accepted = False
    if not urlsplit(page.url).path.startswith("/mt/home/"):
        require_origin(page, host)
        if urlsplit(page.url).path.rstrip("/") != "/mt/login":
            raise StopFlow("unrecognised_agreement_page")
        agreement = page.get_by_text("Data Processing Agreement", exact=True)
        accept = page.get_by_text("Accept All", exact=True)
        if not agreement.count() or accept.count() != 1 or not accept.is_visible():
            raise StopFlow("unrecognised_agreement_page")
        accept.click()
        accepted = True
    page.wait_for_url(re.compile(r"^https://shp\.cardgame-network\.konami\.net/mt/home/"))
    page.get_by_text("Tournament Status", exact=True).wait_for()
    notice = page.get_by_role("heading", name="Pending Tournament Results", exact=True)
    # The notice arrives with the dashboard data and can overlay the menu after it appears.
    if page.get_by_text("Results Not Entered", exact=True).count():
        try:
            notice.wait_for(timeout=2000)
        except BrowserTimeout:
            pass
    if notice.is_visible():
        page.get_by_role("button", name="OK", exact=True).click()
    page.get_by_text("Tournaments/Events", exact=True).click()
    page.get_by_text("Manage Tournaments/Events", exact=True).click()
    page.get_by_role("heading", name="Tournament/Event Search", exact=True).wait_for()
    page.locator("table:visible").filter(has_text="Tournament No.").first.wait_for()
    return {"loginAgreementClicked": accepted}


def optional_button(page, name):
    button = page.get_by_role("button", name=name, exact=True)
    if button.count() == 1 and button.is_visible():
        button.click()


def wizards(page, credentials, entry):
    sign_in = page.get_by_role("button", name="Sign in", exact=True)
    sign_in.wait_for()
    optional_button(page, "Reject Non-Essential Cookies")
    sign_in.click()
    host = "auth.wizards.com"
    wait_origin(page, host)
    email = page.get_by_role("textbox", name="Email address", exact=True)
    email.wait_for()
    optional_button(page, "Reject Non-Essential Cookies")
    fill_pair(page, host, email, page.locator('input[type="password"]:visible'), credentials)
    require_origin(page, host)
    page.get_by_role("button", name="Sign In", exact=True).click()
    wait_origin(page, "eventlink.wizards.com")
    if credentials.get("expected_store"):
        chooser = page.get_by_role("link", name=credentials["expected_store"], exact=True)
        chooser.wait_for()
        target = urlsplit(chooser.get_attribute("href") or "").path
        if not re.fullmatch(r"/stores/\d+/events", target):
            raise StopFlow("store_calendar_link_unverified")
        chooser.click()
        page.wait_for_url(lambda url: urlsplit(url).path == target)
        page.get_by_role("link", name="Calendar", exact=True).wait_for()
        return {"stores": [credentials["expected_store"]]}


def fab(page, credentials, entry):
    host = "gem.fabtcg.com"
    fill_pair(page, host, page.get_by_label("Email address", exact=True),
              page.get_by_label("Password", exact=True), credentials)
    require_origin(page, host)
    page.get_by_role("button", name="Login", exact=True).click()
    page.wait_for_function("""() => !document.querySelector('input[type=password]') ||
        !!document.querySelector('.errorlist, .alert-danger')""")
    require_origin(page, host)
    if page.locator('input[type="password"]:visible').count():
        raise StopFlow("sign_in_not_accepted")
    if urlsplit(page.url).path != urlsplit(entry).path:
        page.goto(entry, wait_until="domcontentloaded")
    page.get_by_role("heading", name="Store dashboard", exact=True).wait_for()


def fanfinity(page, credentials, entry):
    host = "stores.fanfinity.agency"
    fill_pair(page, host, page.get_by_placeholder("Email", exact=True),
              page.locator('input[type="password"]:visible'), credentials)
    require_origin(page, host)
    page.get_by_role("button", name=re.compile(r"^Log in$", re.I)).click()
    wait_origin(page, host)
    events = page.get_by_role("link", name="Upcoming Events", exact=True)
    events.wait_for()
    events.click()
    page.wait_for_url(re.compile(r"^https://stores\.fanfinity\.agency/events(?:\?|$)"))
    page.get_by_role("heading", name=re.compile("^Upcoming events$", re.I)).wait_for()
    page.locator("app-event-overview .event-overview__body").wait_for()


def bandai(page, credentials, entry):
    require_origin(page, "distributor.bandai-tcg-plus.com")
    login = page.get_by_role("button", name="Log In w/ Bandai Namco ID", exact=True)
    english = page.get_by_role("button", name="EN", exact=True)
    english.or_(login).first.wait_for()
    if english.is_visible():
        english.click()
    login.click()
    host = "account.bandainamcoid.com"
    wait_origin(page, host)
    page.get_by_role("heading", name="Log In", exact=True).wait_for()
    # Bandai validates these fields on keyboard/focus events before enabling Log In.
    for field_id, key in (("#mail", "user"), ("#pass", "password")):
        field = page.locator(field_id + ":visible")
        field.wait_for()
        require_origin(page, host)
        field.fill("")
        field.press_sequentially(credentials[key])
        field.press("Tab")
    require_origin(page, host)
    page.get_by_role("button", name=re.compile("^Log In$", re.I)).click()
    # Some accounts see an optional offer to register a passkey after signing in.
    store = "distributor.bandai-tcg-plus.com"
    for _ in range(48):
        if urlsplit(page.url).hostname == store:
            break
        if urlsplit(page.url).hostname == host:
            later = page.get_by_text("Later", exact=True)
            if later.count() == 1 and later.is_visible() and page.get_by_text(re.compile("passkey", re.I)).count():
                later.click()
                break
        page.wait_for_timeout(250)
    wait_origin(page, store)
    # The home dashboard has both a navigation link and a shortcut to the same list.
    page.locator('a[href="#/my_event_list"]:visible').first.click()
    page.get_by_role("heading", name="My Event List", exact=True).wait_for()


def elestrals(page, credentials, entry):
    require_origin(page, "play.elestrals.com")
    page.locator('a[href^="/api/auth/signin"]:visible').first.click()
    host = "auth.elestrals.com"
    wait_origin(page, host)
    page.get_by_role("textbox", name=re.compile("Username or Email", re.I)).fill(credentials["user"])
    require_origin(page, host)
    page.get_by_role("button", name="Continue", exact=True).filter(visible=True).click()
    password = page.locator('input[type="password"]:visible')
    password.wait_for()
    require_origin(page, host)
    password.fill(credentials["password"])
    require_origin(page, host)
    page.get_by_role("button", name="Continue", exact=True).filter(visible=True).click()
    wait_origin(page, "play.elestrals.com")


FLOWS = {"konami": konami, "wizards": wizards, "fab": fab,
         "fanfinity": fanfinity, "bandai": bandai, "elestrals": elestrals}
