"""Accounts: creating one, signing in and out, and what keeps them safe."""
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

from daybook import create_app

from .support import PASSWORD, AppCase, event


class Registering(AppCase):
    def test_creating_an_account_signs_you_in(self):
        response = self.register()
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.headers["Location"], "/")

        page = self.client.get("/")
        self.assertEqual(page.status_code, 200)
        self.assertIn("Signed in as <strong>kevin</strong>", page.get_data(as_text=True))
        self.assertIn("Your account is ready.", page.get_data(as_text=True))

    def test_the_password_is_never_stored_as_it_was_typed(self):
        self.register()
        stored = self.rows("SELECT password_hash FROM users")[0][0]
        self.assertNotIn(PASSWORD, stored)
        self.assertTrue(stored.startswith("pbkdf2:"), stored[:12])

    def test_what_is_wrong_is_said_beside_the_field(self):
        cases = [
            ({"username": "ke"}, "Choose a name of 3 to 30 characters."),
            ({"username": "kev in"}, "Use only letters, numbers, dots, dashes and underscores"),
            ({"password": "short", "again": "short"}, "Use at least 10 characters."),
            ({"again": "something else"}, "The two passwords are not the same."),
            ({"username": "kevinsokoli", "password": "KevinSokoli", "again": "KevinSokoli"}, "different from your name"),
        ]
        for changes, message in cases:
            form = {"username": "kevin", "password": PASSWORD, "again": PASSWORD, **changes}
            response = self.post("/register", form)
            self.assertEqual(response.status_code, 400, changes)
            self.assertIn(message, response.get_data(as_text=True))
        self.assertEqual(self.rows("SELECT COUNT(*) FROM users")[0][0], 0)

    def test_a_name_can_only_be_taken_once_whatever_its_capitals(self):
        self.register("kevin")
        other = self.another_browser()
        response = self.register("Kevin", client=other)
        self.assertEqual(response.status_code, 400)
        self.assertIn("That name is taken.", response.get_data(as_text=True))
        self.assertEqual(self.rows("SELECT COUNT(*) FROM users")[0][0], 1)

    def test_the_form_keeps_the_name_but_never_the_password(self):
        html = self.post("/register", {"username": "kevin", "password": "short", "again": "short"}).get_data(as_text=True)
        self.assertIn('value="kevin"', html)
        self.assertNotIn('value="short"', html)


class RegistrationClosed(AppCase):
    config = {"REGISTRATION_OPEN": False}

    def test_nobody_can_create_an_account_from_the_page(self):
        self.assertEqual(self.client.get("/register").status_code, 403)
        self.assertEqual(self.register().status_code, 403)
        self.assertEqual(self.rows("SELECT COUNT(*) FROM users")[0][0], 0)
        self.assertIn("New accounts are not being taken", self.client.get("/sign-in").get_data(as_text=True))

    def test_an_account_can_still_be_made_from_the_command_line(self):
        runner = self.app.test_cli_runner()
        result = runner.invoke(args=["add-user", "kevin"], input=f"{PASSWORD}\n{PASSWORD}\n")
        self.assertEqual(result.exit_code, 0, result.output)
        self.assertIn("Created the account kevin.", result.output)
        self.assertEqual(self.sign_in().status_code, 302)

    def test_the_command_line_follows_the_same_rules(self):
        runner = self.app.test_cli_runner()
        self.assertNotEqual(runner.invoke(args=["add-user", "kevin"], input="short\nshort\n").exit_code, 0)
        self.assertNotEqual(runner.invoke(args=["add-user", "k!"], input=f"{PASSWORD}\n{PASSWORD}\n").exit_code, 0)
        runner.invoke(args=["add-user", "kevin"], input=f"{PASSWORD}\n{PASSWORD}\n")
        again = runner.invoke(args=["add-user", "KEVIN"], input=f"{PASSWORD}\n{PASSWORD}\n")
        self.assertIn("That name is taken.", again.output)
        self.assertEqual(self.rows("SELECT COUNT(*) FROM users")[0][0], 1)


class SigningIn(AppCase):
    def setUp(self):
        super().setUp()
        self.register()
        self.post("/sign-out")

    def test_the_right_name_and_password_let_you_in(self):
        response = self.sign_in()
        self.assertEqual((response.status_code, response.headers["Location"]), (302, "/"))
        self.assertEqual(self.client.get("/").status_code, 200)

    def test_the_name_is_not_fussy_about_capitals_or_spaces(self):
        self.assertEqual(self.sign_in("  KEVIN ").status_code, 302)

    def test_a_wrong_password_and_a_wrong_name_get_the_same_answer(self):
        wrong_password = self.sign_in(password="not the password")
        wrong_name = self.sign_in(name="nobody")
        for response in (wrong_password, wrong_name):
            self.assertEqual(response.status_code, 401)
            self.assertIn("That name and password do not match.", response.get_data(as_text=True))
        self.assertEqual(self.client.get("/").status_code, 302)

    def test_leaving_a_field_empty_is_not_counted_as_a_wrong_try(self):
        self.assertEqual(self.sign_in(password="").status_code, 400)
        self.assertEqual(self.rows("SELECT COUNT(*) FROM sign_in_failures")[0][0], 0)

    def test_after_signing_in_you_land_where_you_were_going(self):
        response = self.client.get("/account")
        self.assertEqual(response.headers["Location"], "/sign-in?next=/account")
        self.assertEqual(self.sign_in(next="/account").headers["Location"], "/account")

    def test_you_are_never_sent_to_another_site_afterwards(self):
        for bad in ["https://example.com/", "//example.com/", "/\\example.com", "javascript:alert(1)"]:
            self.post("/sign-out")
            self.assertEqual(self.sign_in(next=bad).headers["Location"], "/", bad)

    def test_five_wrong_tries_lock_the_name_for_a_while(self):
        for _ in range(5):
            self.assertEqual(self.sign_in(password="a wrong guess").status_code, 401)
        locked = self.sign_in()                       # even the right password, now
        self.assertEqual(locked.status_code, 429)
        self.assertIn("Too many wrong tries", locked.get_data(as_text=True))
        self.assertEqual(self.client.get("/").status_code, 302)

        later = datetime.now(timezone.utc) + timedelta(minutes=16)
        with mock.patch("daybook.clock.now", return_value=later):
            self.assertEqual(self.sign_in().status_code, 302)

    def test_a_lock_on_one_name_does_not_touch_another(self):
        self.register("alex", client=self.another_browser())
        for _ in range(5):
            self.sign_in(password="a wrong guess")
        self.assertEqual(self.sign_in("alex").status_code, 302)

    def test_signing_in_wipes_the_count_of_wrong_tries(self):
        for _ in range(4):
            self.sign_in(password="a wrong guess")
        self.assertEqual(self.sign_in().status_code, 302)
        self.assertEqual(self.rows("SELECT COUNT(*) FROM sign_in_failures")[0][0], 0)

    def test_signing_out_takes_a_form_not_a_link(self):
        self.sign_in()
        self.assertEqual(self.client.get("/sign-out").status_code, 405)
        self.assertEqual(self.client.get("/").status_code, 200)
        self.assertEqual(self.post("/sign-out").status_code, 302)
        self.assertEqual(self.client.get("/").status_code, 302)

    def test_a_signed_in_visitor_skips_the_sign_in_and_register_pages(self):
        self.sign_in()
        self.assertEqual(self.client.get("/sign-in").headers["Location"], "/")
        self.assertEqual(self.client.get("/register").headers["Location"], "/")


class Protection(AppCase):
    def test_a_form_without_its_token_is_refused(self):
        response = self.client.post("/register", data={"username": "kevin", "password": PASSWORD, "again": PASSWORD})
        self.assertEqual(response.status_code, 400)
        self.assertIn("Reload the page and try again.", response.get_data(as_text=True))
        self.assertEqual(self.rows("SELECT COUNT(*) FROM users")[0][0], 0)

    def test_a_token_from_someone_elses_browser_is_refused(self):
        stolen = self.token(self.another_browser())
        response = self.client.post("/register", data={"csrf_token": stolen, "username": "kevin", "password": PASSWORD, "again": PASSWORD})
        self.assertEqual(response.status_code, 400)

    def test_signing_in_starts_a_fresh_session(self):
        before = self.token()
        self.register()
        self.assertNotEqual(self.token(), before)

    def test_the_cookie_is_closed_to_scripts_and_other_sites(self):
        response = self.register()
        cookie = response.headers["Set-Cookie"]
        self.assertIn("HttpOnly", cookie)
        self.assertIn("SameSite=Lax", cookie)
        self.assertNotIn("Secure", cookie)

    def test_the_cookie_is_https_only_when_the_app_is_told_it_is_on_https(self):
        with mock.patch.dict("os.environ", {"DAYBOOK_HTTPS": "1"}):
            app = create_app({"TESTING": True, "SECRET_KEY": "x", "PASSWORD_HASH_METHOD": "pbkdf2:sha256:1000"}, instance_path=self.folder)
        self.assertTrue(app.config["SESSION_COOKIE_SECURE"])
        self.assertIn("Secure", app.test_client().get("/sign-in").headers["Set-Cookie"])

    def test_the_signing_key_is_made_once_and_kept_out_of_the_code(self):
        first = create_app({"TESTING": True}, instance_path=self.folder)
        key = Path(self.folder, "secret_key")
        self.assertTrue(key.exists())
        self.assertEqual(len(first.config["SECRET_KEY"]), 64)
        second = create_app({"TESTING": True}, instance_path=self.folder)
        self.assertEqual(first.config["SECRET_KEY"], second.config["SECRET_KEY"])

    def test_a_key_from_the_environment_wins(self):
        with mock.patch.dict("os.environ", {"DAYBOOK_SECRET_KEY": "from the environment"}):
            app = create_app({"TESTING": True}, instance_path=self.folder)
        self.assertEqual(app.config["SECRET_KEY"], "from the environment")

    def test_a_cookie_signed_with_another_key_is_worth_nothing(self):
        self.register()
        other = create_app({"TESTING": True, "SECRET_KEY": "a different key", "PASSWORD_HASH_METHOD": "pbkdf2:sha256:1000"}, instance_path=self.folder)
        forged = other.test_client()
        with forged.session_transaction() as session:
            session["user_id"] = 1
            session["token"] = self.rows("SELECT session_token FROM users")[0][0]
        cookie = forged.get_cookie("daybook")
        self.another = self.another_browser()
        self.another.set_cookie("daybook", cookie.value)
        self.assertEqual(self.another.get("/").status_code, 302)


class LookingAfterAnAccount(AppCase):
    def setUp(self):
        super().setUp()
        self.register()
        self.phone = self.another_browser()         # the same person, signed in somewhere else
        self.sign_in(client=self.phone)

    def test_the_account_page_needs_you_to_be_signed_in(self):
        self.assertEqual(self.another_browser().get("/account").status_code, 302)
        page = self.client.get("/account").get_data(as_text=True)
        self.assertIn("with 0 events on the calendar", page)

    def test_the_account_page_counts_your_events(self):
        self.api("POST", "/api/events", event())
        self.assertIn("with 1 event on the calendar", self.client.get("/account").get_data(as_text=True))

    def test_changing_the_password(self):
        new = "a brand new password"
        response = self.post("/account/password", {"current": PASSWORD, "new": new, "again": new})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.client.get("/").status_code, 200, "this device stays signed in")
        self.assertEqual(self.phone.get("/").status_code, 302, "the other device is signed out")

        fresh = self.another_browser()
        self.assertEqual(self.sign_in(client=fresh).status_code, 401, "the old password no longer works")
        self.assertEqual(self.sign_in(password=new, client=fresh).status_code, 302)

    def test_changing_the_password_needs_the_current_one(self):
        cases = [
            ({"current": "not it"}, "That is not your current password."),
            ({"new": "short", "again": "short"}, "Use at least 10 characters."),
            ({"again": "does not match"}, "The two new passwords are not the same."),
        ]
        for changes, message in cases:
            form = {"current": PASSWORD, "new": "a brand new password", "again": "a brand new password", **changes}
            response = self.post("/account/password", form)
            self.assertEqual(response.status_code, 400, changes)
            self.assertIn(message, response.get_data(as_text=True))
        self.assertEqual(self.phone.get("/").status_code, 200, "nothing changed, so nobody was signed out")
        self.assertEqual(self.sign_in(client=self.another_browser()).status_code, 302)

    def test_signing_out_everywhere(self):
        self.assertEqual(self.post("/account/sign-out-everywhere").status_code, 302)
        self.assertEqual(self.client.get("/").status_code, 302)
        self.assertEqual(self.phone.get("/").status_code, 302)
        self.assertEqual(self.sign_in().status_code, 302, "the password still works")

    def test_deleting_the_account_needs_the_password(self):
        self.api("POST", "/api/events", event())
        response = self.post("/account/delete", {"password": "not it"})
        self.assertEqual(response.status_code, 400)
        self.assertIn("nothing was deleted", response.get_data(as_text=True))
        self.assertEqual(self.rows("SELECT COUNT(*) FROM users")[0][0], 1)
        self.assertEqual(self.rows("SELECT COUNT(*) FROM events")[0][0], 1)

    def test_deleting_the_account_removes_it_and_its_events(self):
        self.api("POST", "/api/events", event())
        self.assertEqual(self.post("/account/delete", {"password": PASSWORD}).status_code, 302)
        self.assertEqual(self.rows("SELECT COUNT(*) FROM users")[0][0], 0)
        self.assertEqual(self.rows("SELECT COUNT(*) FROM events")[0][0], 0)
        self.assertEqual(self.phone.get("/").status_code, 302, "the other device is signed out too")
        self.assertEqual(self.sign_in().status_code, 401)
        self.assertEqual(self.register().status_code, 302, "the name is free again")


if __name__ == "__main__":
    unittest.main()
