"""Offline regression checks for organiser access and the recurring Konami agreement."""
import contextlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import event_access as access
from login_flows import StopFlow, bandai, konami

from playwright.sync_api import sync_playwright


class ConfigurationTests(unittest.TestCase):
    def test_runtime_precedes_selected_private_keys(self):
        names = access.key_names("konami", 1, True)
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"kcgn_id": "runtime-id"}, clear=True):
            path = Path(tmp) / ".env"
            path.write_text("kcgn_id=file-id\nkcgn_password='value $HOME # sample'\n"
                            "kcgn_nationGroupCode=EU\nother_password=unused\n", encoding="utf-8")
            selected = access.settings(names, path)
            self.assertEqual(selected, {"entry": None, "user": "runtime-id",
                                        "password": "value $HOME # sample", "region": "EU"})

    def test_denied_file_stops(self):
        with patch.dict(os.environ, {}, clear=True), patch.object(Path, "open", side_effect=PermissionError):
            with self.assertRaisesRegex(StopFlow, "private_configuration_unavailable"):
                access.settings({"user": "kcgn_id"}, Path("fake.env"))

    def test_expected_provider_and_configured_targets(self):
        wrong = ["http://gem.fabtcg.com/store/a/", "https://gem.fabtcg.com.example/store/a/",
                 "https://user@gem.fabtcg.com/store/a/", "https://gem.fabtcg.com/player/"]
        for url in wrong:
            with self.subTest(url=url), self.assertRaises(StopFlow):
                access.entry_url("fab", url)
        self.assertEqual(access.entry_url("fab", "https://gem.fabtcg.com/store/example/"),
                         "https://gem.fabtcg.com/store/example/")
        self.assertEqual(access.key_names("fab", 2, True)["entry"], "fab_gem_url2")
        with self.assertRaisesRegex(StopFlow, "store_entry_url_required"):
            access.entry_url("riftbound", None)

    def cli(self, *args):
        output = io.StringIO()
        with patch.object(sys, "argv", ["event_access.py", *args]), contextlib.redirect_stdout(output):
            status = access.main()
        return status, json.loads(output.getvalue())

    def test_missing_credentials_report_only_names(self):
        with patch.dict(os.environ, {"kcgn_password": "synthetic-secret"}, clear=True):
            status, data = self.cli("login", "konami")
        self.assertEqual(status, 2)
        self.assertIn("kcgn_id", data["view"])
        self.assertNotIn("synthetic-secret", json.dumps(data))

    def test_riot_requires_operator_without_reading_secrets(self):
        with patch.object(access, "settings", side_effect=AssertionError("secret read")):
            status, data = self.cli("login", "riftbound")
        self.assertEqual((status, data["view"]), (2, "interactive_riot_sign_in_required"))

    def test_wrong_store_fails_even_on_authenticated_session(self):
        observed = {"login": "authenticated", "view": "organizer_dashboard", "stores": ["P9 Card Game A"]}
        with patch.object(access, "tabbit_result", return_value=observed):
            status, data = self.cli("session", "fab", "--tab", "7", "--expected-store", "P9 Card Game B")
        self.assertEqual((status, data["storeCheck"]), (2, "unverified"))

    def test_unavailable_tabbit_reports_an_actionable_result(self):
        with patch.object(access, "tabbit_result", side_effect=StopFlow("tabbit_read_unavailable")):
            status, data = self.cli("session", "bandai", "--tab", "7")
        self.assertEqual((status, data["view"]), (2, "tabbit_read_unavailable"))


class BrowserTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runtime = sync_playwright().start()
        cls.browser = cls.runtime.chromium.launch()

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.runtime.stop()

    def setUp(self):
        self.context = self.browser.new_context(service_workers="block")
        self.page = self.context.new_page()
        self.page.set_default_timeout(1500)
        self.pages = {}
        self.visited = []
        self.context.route("**/*", self.respond)

    def tearDown(self):
        self.context.close()

    def respond(self, route):
        address = route.request.url
        self.visited.append(address)
        html = self.pages.get(address)
        if html is None:
            route.fulfill(status=404, body="Unknown synthetic route")
        else:
            route.fulfill(content_type="text/html; charset=utf-8", body=html)

    def read(self, address, html):
        self.pages[address] = html
        self.page.goto(address)
        return access.observe(self.page)

    def test_public_elestrals_event_is_not_login_proof(self):
        data = self.read("https://play.elestrals.com/events/fixture",
                         "<h1>P9 Locals</h1><p>P9 Card Game</p><button>Register</button>")
        self.assertEqual(data["login"], "unverified")

    def test_personal_elestrals_account_does_not_prove_organiser_role(self):
        html = '<nav><a href="/api/auth/signout">Logout</a></nav><h1>Events</h1>'
        data = self.read("https://play.elestrals.com/events", html)
        self.assertEqual((data["view"], data["stores"]), ("personal_account", []))

    def test_unknown_host_ignores_organiser_text(self):
        data = self.read("https://example.test/mt/home/",
                         "<p>Logged In</p><p>Tournaments/Events</p><p>Tournament Status</p>")
        self.assertEqual(data["login"], "unverified")

    def test_eventlink_blank_calendar_does_not_assert_zero(self):
        html = '<button>Log out</button><a>Calendar</a><a>Agenda</a>'
        data = self.read("https://eventlink.wizards.com/stores/1/events", html)
        self.assertEqual(data["view"], "event_calendar")
        self.assertNotIn("visibleEventRows", data)

    def test_fanfinity_explicit_filtered_empty(self):
        html = ('<nav><a href="/events">Upcoming Events</a></nav><p>P9 Card Game Example</p>'
                '<h1>Upcoming events</h1><p>There are no upcoming events with your current filters.</p>')
        data = self.read("https://stores.fanfinity.agency/events", html)
        self.assertEqual((data["view"], data["visibleEventRows"]), ("event_list", 0))

    def test_bandai_public_sign_out_label_is_insufficient(self):
        html = "<h1>Event Manager Web</h1><button>Sign out</button><button>Log In w/ Bandai Namco ID</button>"
        data = self.read("https://distributor.bandai-tcg-plus.com/", html)
        self.assertNotEqual(data["login"], "authenticated")

    def test_bandai_keyboard_validation_and_store_readback(self):
        shop = "https://distributor.bandai-tcg-plus.com"
        identity = "https://account.bandainamcoid.com/login.html"
        self.pages[shop + "/"] = (
            '<button onclick="this.hidden=true; document.querySelector(\'#go\').hidden=false">EN</button>'
            f'<button id="go" hidden onclick="location.href=\'{identity}\'">Log In w/ Bandai Namco ID</button>')
        self.pages[identity] = (
            '<h1>Log In</h1><input id="mail" onkeyup="this.dataset.typed=1">'
            '<input id="pass" type="password" onkeyup="this.dataset.typed=1" '
            'onblur="document.querySelector(\'#go\').disabled=!this.dataset.typed || !document.querySelector(\'#mail\').dataset.typed">'
            f'<button id="go" disabled onclick="location.href=\'{shop}/store\'">Log In</button>')
        self.pages[shop + "/store"] = (
            '<span class="navbar-text">P9 Card Game Test</span><p>Event Applications</p>'
            '<a href="#/my_event_list">My Events</a><a href="#/my_event_list">My Events</a><h2>My Event List</h2>'
            '<li class="calendar-nav-gametitle">DIGIMON CARD GAME</li>')
        self.page.goto(shop + "/")
        bandai(self.page, {"user": "sample@example.invalid", "password": "Fixture123"}, shop + "/")
        result = access.observe(self.page)
        self.assertEqual((result["view"], result["stores"], result["games"]),
                         ("event_list", ["P9 Card Game Test"], ["DIGIMON CARD GAME"]))

    def test_riftbound_org_requires_store_and_controls(self):
        address = "https://rgn.playriftbound.com/en-US/org/example/events"
        html = "<h1>P9 CARD GAME EXAMPLE</h1><a>Manage Organization</a><button>Add Event</button><p>Upcoming Events</p>"
        self.assertEqual(self.read(address, html)["view"], "event_list")
        self.assertNotEqual(self.read(address, html.replace("Add Event", "Events"))["login"], "authenticated")

    def konami_fixture(self, gate):
        origin = "https://shp.cardgame-network.konami.net"
        self.pages[origin + "/mt/"] = (
            '<select><option value="eu">Europa</option></select><input aria-label="ID">'
            '<input aria-label="Password" role="textbox" type="password">'
            f'<button onclick="location.href=\'{gate}\'">Agree to Terms of Use and log in.</button>')
        self.pages[origin + gate] = ('<h1>Data Processing Agreement</h1>'
                                     '<a href="/mt/home/">Accept All</a>')
        self.pages[origin + "/mt/home/"] = (
            '<p>Logged In</p><p>Store</p><p>P9 Card Game Example</p><p>Tournament Status</p>'
            '<button>Tournaments/Events</button><button>Manage Tournaments/Events</button>'
            '<h2>Tournament/Event Search</h2><table><thead><tr><th>Tournament No.</th></tr></thead>'
            '<tbody><tr><td>Game</td><td>Date</td><td>Store</td><td>E26-123</td></tr></tbody></table>')
        self.page.goto(origin + "/mt/")
        return origin

    def test_recurring_konami_agreement_click_and_event_readback(self):
        origin = self.konami_fixture("/mt/login")
        notes = konami(self.page, {"user": "example", "password": "test", "region": "Europa"}, origin + "/mt/")
        self.assertTrue(notes["loginAgreementClicked"])
        self.assertEqual(self.visited.count(origin + "/mt/home/"), 1)
        result = access.observe(self.page)
        self.assertEqual((result["stores"], result["visibleEventRows"], result["sampleEventIds"]),
                         (["P9 Card Game Example"], 1, ["E26-123"]))
        self.page.locator("tbody").evaluate("element => element.replaceChildren()")
        result = access.observe(self.page)
        self.assertEqual(result["view"], "event_list_loading")
        self.assertNotIn("visibleEventRows", result)

    def test_other_konami_agreement_is_not_accepted(self):
        origin = self.konami_fixture("/mt/other-agreement")
        with self.assertRaisesRegex(StopFlow, "unrecognised_agreement_page"):
            konami(self.page, {"user": "example", "password": "test", "region": "eu"}, origin + "/mt/")
        self.assertNotIn(origin + "/mt/home/", self.visited)


if __name__ == "__main__":
    unittest.main()
