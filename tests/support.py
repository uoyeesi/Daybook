"""Shared by every test: a fresh app on a throwaway database, and a few shortcuts."""
from __future__ import annotations

import re
import shutil
import tempfile
import unittest

from daybook import create_app

PASSWORD = "correct horse battery"


class AppCase(unittest.TestCase):
    """Each test gets its own app, its own empty database and its own browser."""

    config: dict = {}

    def setUp(self):
        self.folder = tempfile.mkdtemp(prefix="daybook-test-")
        self.addCleanup(shutil.rmtree, self.folder, ignore_errors=True)
        self.app = create_app(
            {
                "TESTING": True,
                "SECRET_KEY": "for tests only",
                # The real setting is deliberately slow. Tests use a quick one.
                "PASSWORD_HASH_METHOD": "pbkdf2:sha256:1000",
                **self.config,
            },
            instance_path=self.folder,
        )
        self.client = self.app.test_client()

    def another_browser(self):
        """A second client with its own cookies: another device, or another person."""
        return self.app.test_client()

    def token(self, client=None) -> str:
        """The hidden token every page carries. A form or an API call must send it back."""
        html = (client or self.client).get("/", follow_redirects=True).get_data(as_text=True)
        match = re.search(r'name="csrf-token" content="([^"]+)"', html)
        self.assertIsNotNone(match, "the page has no token")
        return match.group(1)

    def post(self, path, data=None, client=None):
        """Sends a form the way a browser would, token included."""
        client = client or self.client
        return client.post(path, data={"csrf_token": self.token(client), **(data or {})})

    def register(self, name="kevin", password=PASSWORD, client=None):
        return self.post("/register", {"username": name, "password": password, "again": password}, client)

    def sign_in(self, name="kevin", password=PASSWORD, client=None, **more):
        return self.post("/sign-in", {"username": name, "password": password, **more}, client)

    def api(self, method, path, json=None, client=None):
        """Calls the API the way the calendar page does."""
        client = client or self.client
        return client.open(path, method=method, json=json, headers={"X-CSRF-Token": self.token(client)})

    def rows(self, sql, *values):
        """Looks straight into the database."""
        from daybook.database import connect

        connection = connect(self.app.config["DATABASE"])
        try:
            return connection.execute(sql, values).fetchall()
        finally:
            connection.close()


def event(**changes) -> dict:
    """A valid event, with anything given changed."""
    return {"title": "Dentist", "date": "2027-03-09", "time": "09:30", "repeat": "none", "notes": "", **changes}
