"""The pages themselves, and what every answer from the app carries."""
import mimetypes
import re
import unittest

from daybook import create_app

from .support import AppCase


class Pages(AppCase):
    def test_a_visitor_is_sent_to_sign_in(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.headers["Location"], "/sign-in?next=/")

    def test_the_calendar_page_tells_its_script_where_the_api_is(self):
        self.register()
        html = self.client.get("/").get_data(as_text=True)
        for expected in [
            'data-events="/api/events"', 'data-import="/api/import"', 'data-sign-in="/sign-in"',
            'data-first-year="2021"', 'data-last-year="2100"',
            'src="/static/calendar-rules.js"', 'src="/static/calendar-page.js"',
            'min="2021-01-01"', 'max="2100-12-31"',
        ]:
            self.assertIn(expected, html)

    def test_the_calendar_page_has_a_switch_for_each_kind_of_day(self):
        self.register()
        html = self.client.get("/").get_data(as_text=True)
        for kind in ["federal", "observance", "market", "mine"]:
            self.assertIn(f'id="cal-show-{kind}"', html)
        # where the page says a month is outside the loaded Fed and report dates
        self.assertIn('id="cal-coverage"', html)

    def test_no_page_has_script_or_style_written_into_it(self):
        """The browser is told to run nothing written into a page. So nothing may be."""
        self.register()
        signed_in = [self.client.get(path).get_data(as_text=True) for path in ["/", "/account", "/nothing-here"]]
        visitor = self.another_browser()
        signed_out = [visitor.get(path).get_data(as_text=True) for path in ["/sign-in", "/register"]]
        for html in signed_in + signed_out:
            self.assertIsNone(re.search(r"<script(?![^>]*\bsrc=)", html), "a script written into the page")
            self.assertIsNone(re.search(r"<style\b|\sstyle=|\son[a-z]+=", html), "a style or handler written into the page")

    def test_what_someone_types_is_shown_as_text_never_as_markup(self):
        nasty = '"><script>alert(1)</script>'
        html = self.post("/register", {"username": nasty, "password": "x", "again": "x"}).get_data(as_text=True)
        self.assertNotIn("<script>alert(1)</script>", html)
        self.assertIn("&lt;script&gt;", html)

    def test_an_address_that_does_not_exist_gets_a_proper_page(self):
        response = self.client.get("/nothing-here")
        self.assertEqual(response.status_code, 404)
        html = response.get_data(as_text=True)
        self.assertIn("That page is not here.", html)
        self.assertIn("Go to the calendar", html)

    def test_every_answer_carries_the_same_safety_headers(self):
        self.register()
        for path in ["/", "/account", "/api/events", "/nothing-here", "/static/styles.css"]:
            with self.client.get(path) as response:
                headers = response.headers
            policy = headers["Content-Security-Policy"]
            self.assertIn("default-src 'self'", policy, path)
            self.assertIn("frame-ancestors 'none'", policy, path)
            self.assertNotIn("unsafe", policy, path)
            self.assertEqual(headers["X-Content-Type-Options"], "nosniff", path)
            self.assertEqual(headers["X-Frame-Options"], "DENY", path)
            self.assertEqual(headers["Referrer-Policy"], "same-origin", path)

    def test_pages_and_api_answers_are_never_kept_by_the_browser(self):
        self.register()
        for path in ["/", "/account", "/api/events", "/sign-in"]:
            self.assertEqual(self.client.get(path).headers["Cache-Control"], "no-store", path)
        with self.client.get("/static/styles.css") as response:
            self.assertNotEqual(response.headers.get("Cache-Control"), "no-store")

    def test_the_files_a_page_needs_are_all_there(self):
        for path, kind in [
            ("/static/styles.css", "text/css"),
            ("/static/calendar-rules.js", "javascript"),
            ("/static/calendar-page.js", "javascript"),
            ("/static/favicon.svg", "image/svg+xml"),
            ("/static/fonts/FiraSans-Regular.woff2", "font/woff2"),
            ("/static/fonts/FiraSans-Medium.woff2", "font/woff2"),
            ("/static/fonts/FiraSans-Bold.woff2", "font/woff2"),
        ]:
            with self.client.get(path) as response:
                self.assertEqual(response.status_code, 200, path)
                self.assertIn(kind, response.headers["Content-Type"], path)

    def test_scripts_are_served_as_scripts_whatever_the_computer_calls_them(self):
        """Some Windows machines list .js as plain text. A browser told not to
        guess would then refuse to run the calendar, so the app must not ask."""
        mimetypes.add_type("text/plain", ".js")
        mimetypes.add_type("text/plain", ".css")
        self.addCleanup(mimetypes.add_type, "text/javascript", ".js")
        self.addCleanup(mimetypes.add_type, "text/css", ".css")

        app = create_app({"TESTING": True, "SECRET_KEY": "x", "PASSWORD_HASH_METHOD": "pbkdf2:sha256:1000"}, instance_path=self.folder)
        client = app.test_client()

        for path, kind in [("/static/calendar-page.js", "text/javascript"), ("/static/calendar-rules.js", "text/javascript"), ("/static/styles.css", "text/css")]:
            with client.get(path) as response:
                self.assertTrue(response.headers["Content-Type"].startswith(kind), (path, response.headers["Content-Type"]))
                self.assertEqual(response.headers["X-Content-Type-Options"], "nosniff")

    def test_every_file_the_stylesheet_and_pages_point_to_exists(self):
        self.register()
        with self.client.get("/static/styles.css") as response:
            css = response.get_data(as_text=True)
        html = self.client.get("/").get_data(as_text=True)
        addresses = ["/static/" + name for name in re.findall(r'url\("([^"]+)"\)', css)]
        addresses += re.findall(r'(?:src|href)="(/static/[^"]+)"', html)
        self.assertGreaterEqual(len(addresses), 7)
        for address in addresses:
            with self.client.get(address) as response:
                self.assertEqual(response.status_code, 200, address)

    def test_the_sign_in_page_fills_in_for_password_managers(self):
        html = self.client.get("/sign-in").get_data(as_text=True)
        self.assertIn('autocomplete="username"', html)
        self.assertIn('autocomplete="current-password"', html)
        self.assertIn('autocomplete="new-password"', self.client.get("/register").get_data(as_text=True))


if __name__ == "__main__":
    unittest.main()
