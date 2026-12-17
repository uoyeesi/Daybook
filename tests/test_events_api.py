"""The events API: what the calendar page talks to."""
import unittest
from unittest import mock

from .support import AppCase, event


class NotSignedIn(AppCase):
    def test_every_call_is_refused_in_json(self):
        calls = [("GET", "/api/events"), ("POST", "/api/events"), ("PUT", "/api/events/a"), ("DELETE", "/api/events/a"), ("POST", "/api/import")]
        for method, path in calls:
            response = self.api(method, path, event())
            self.assertEqual(response.status_code, 401, (method, path))
            self.assertEqual(response.get_json(), {"error": "Sign in first."})


class Events(AppCase):
    def setUp(self):
        super().setUp()
        self.register()

    def add(self, **changes):
        response = self.api("POST", "/api/events", event(**changes))
        self.assertEqual(response.status_code, 201, response.get_data(as_text=True))
        return response.get_json()["event"]

    def listed(self, client=None):
        return self.api("GET", "/api/events", client=client).get_json()["events"]

    # adding

    def test_an_empty_calendar_is_an_empty_list(self):
        self.assertEqual(self.listed(), [])

    def test_adding_an_event_gives_it_back_with_an_id_and_a_version(self):
        made = self.add()
        self.assertEqual({k: made[k] for k in event()}, event())
        self.assertEqual(made["version"], 1)
        self.assertRegex(made["id"], r"^e[0-9a-f]{16}$")
        self.assertEqual(self.listed(), [made])

    def test_the_page_may_choose_the_id(self):
        self.assertEqual(self.add(id="from-the-page")["id"], "from-the-page")

    def test_a_change_without_the_token_is_refused(self):
        response = self.client.post("/api/events", json=event())
        self.assertEqual(response.status_code, 400)
        self.assertIn("error", response.get_json())
        self.assertEqual(self.listed(), [])

    def test_an_event_that_breaks_the_rules_is_refused_field_by_field(self):
        response = self.api("POST", "/api/events", event(title=" ", date="2027-02-30", time="25:00"))
        self.assertEqual(response.status_code, 400)
        self.assertEqual(sorted(response.get_json()["fields"]), ["date", "time", "title"])
        self.assertEqual(self.listed(), [])

    def test_an_unusable_id_is_refused(self):
        response = self.api("POST", "/api/events", event(id="../../etc"))
        self.assertEqual(response.status_code, 400)
        self.assertIn("id", response.get_json()["fields"])

    def test_anything_that_is_not_json_is_refused(self):
        token = self.token()
        for body in ["not json", "[1, 2]", '"text"']:
            response = self.client.post("/api/events", data=body, content_type="application/json", headers={"X-CSRF-Token": token})
            self.assertEqual(response.status_code, 400, body)
            self.assertEqual(response.get_json(), {"error": "Send the event as JSON."})

    def test_sending_the_same_new_event_twice_keeps_one(self):
        self.add(id="once")
        again = self.api("POST", "/api/events", event(id="once", title="A retry"))
        self.assertEqual(again.status_code, 409)
        self.assertEqual(again.get_json()["event"]["title"], "Dentist")
        self.assertEqual(len(self.listed()), 1)

    def test_a_full_calendar_takes_no_more(self):
        with mock.patch("daybook.rules.MAX_EVENTS", 2):
            self.add()
            self.add()
            response = self.api("POST", "/api/events", event())
        self.assertEqual(response.status_code, 400)
        self.assertIn("The calendar is full", response.get_json()["error"])
        self.assertEqual(len(self.listed()), 2)

    def test_the_list_comes_in_date_and_time_order(self):
        self.add(title="Later that day", date="2027-03-09", time="15:00")
        self.add(title="Next month", date="2027-04-01", time="")
        self.add(title="All day", date="2027-03-09", time="")
        self.add(title="Morning", date="2027-03-09", time="08:00")
        self.assertEqual([e["title"] for e in self.listed()], ["All day", "Morning", "Later that day", "Next month"])

    # changing

    def test_changing_an_event_raises_its_version(self):
        made = self.add()
        response = self.api("PUT", f"/api/events/{made['id']}", event(title="Dentist, moved", date="2027-03-10", version=1))
        self.assertEqual(response.status_code, 200)
        changed = response.get_json()["event"]
        self.assertEqual((changed["title"], changed["date"], changed["version"]), ("Dentist, moved", "2027-03-10", 2))
        self.assertEqual(self.listed(), [changed])

    def test_a_change_made_from_an_old_copy_is_not_allowed_to_overwrite_a_newer_one(self):
        made = self.add()
        url = f"/api/events/{made['id']}"
        self.api("PUT", url, event(title="Changed on the phone", version=1))

        stale = self.api("PUT", url, event(title="Changed on the laptop", version=1))

        self.assertEqual(stale.status_code, 409)
        self.assertEqual(stale.get_json()["event"]["title"], "Changed on the phone")
        self.assertEqual(stale.get_json()["event"]["version"], 2)
        self.assertEqual(self.listed()[0]["title"], "Changed on the phone")

    def test_once_it_has_the_latest_copy_the_change_goes_through(self):
        made = self.add()
        url = f"/api/events/{made['id']}"
        self.api("PUT", url, event(title="Changed on the phone", version=1))
        latest = self.api("PUT", url, event(title="Changed on the laptop", version=1)).get_json()["event"]

        retry = self.api("PUT", url, event(title="Changed on the laptop", version=latest["version"]))

        self.assertEqual(retry.status_code, 200)
        self.assertEqual(self.listed()[0]["title"], "Changed on the laptop")
        self.assertEqual(self.listed()[0]["version"], 3)

    def test_a_change_must_say_which_version_it_started_from(self):
        made = self.add()
        for version in [None, "1", 1.5, True]:
            body = event(title="Changed")
            if version is not None:
                body["version"] = version
            response = self.api("PUT", f"/api/events/{made['id']}", body)
            self.assertEqual(response.status_code, 400, version)
        self.assertEqual(self.listed()[0]["title"], "Dentist")

    def test_a_change_that_breaks_the_rules_is_refused(self):
        made = self.add()
        response = self.api("PUT", f"/api/events/{made['id']}", event(title="", version=1))
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.get_json()["fields"], {"title": "Give the event a name."})
        self.assertEqual(self.listed(), [made])

    def test_changing_an_event_that_is_gone_says_so(self):
        response = self.api("PUT", "/api/events/never-existed", event(version=1))
        self.assertEqual(response.status_code, 404)
        self.assertIn("may have been deleted on another device", response.get_json()["error"])

    # removing

    def test_deleting_an_event(self):
        made = self.add()
        self.assertEqual(self.api("DELETE", f"/api/events/{made['id']}").status_code, 204)
        self.assertEqual(self.listed(), [])
        self.assertEqual(self.api("DELETE", f"/api/events/{made['id']}").status_code, 404)

    # two devices

    def test_another_device_signed_in_to_the_same_account_sees_the_same_events(self):
        phone = self.another_browser()
        self.sign_in(client=phone)
        made = self.add()
        self.assertEqual(self.listed(phone), [made])

        self.api("DELETE", f"/api/events/{made['id']}", client=phone)
        self.assertEqual(self.listed(), [])

    # two people

    def test_one_person_never_sees_or_touches_another_persons_events(self):
        mine = self.add(id="shared-id", title="Mine")
        alex = self.another_browser()
        self.register("alex", client=alex)

        self.assertEqual(self.listed(alex), [])
        self.assertEqual(self.api("PUT", "/api/events/shared-id", event(title="Taken over", version=1), client=alex).status_code, 404)
        self.assertEqual(self.api("DELETE", "/api/events/shared-id", client=alex).status_code, 404)
        self.assertEqual(self.listed(), [mine])

    def test_two_people_can_use_the_same_id_without_meeting(self):
        self.add(id="same", title="Kevin's")
        alex = self.another_browser()
        self.register("alex", client=alex)
        response = self.api("POST", "/api/events", event(id="same", title="Alex's"), client=alex)
        self.assertEqual(response.status_code, 201)
        self.assertEqual([e["title"] for e in self.listed()], ["Kevin's"])
        self.assertEqual([e["title"] for e in self.listed(alex)], ["Alex's"])

    # backup files

    def backup(self, *events):
        return {"app": "calendar", "version": 1, "saved": "2026-12-16T02:00:00.000Z", "events": list(events)}

    def test_loading_a_backup_file_brings_its_events_in(self):
        response = self.api("POST", "/api/import", self.backup(event(id="a"), event(id="b", title="Haircut", date="2027-04-02", time="")))
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertEqual((data["added"], data["updated"], data["skipped"]), (2, 0, 0))
        self.assertEqual([e["id"] for e in data["events"]], ["a", "b"])
        self.assertEqual(self.listed(), data["events"])

    def test_loading_the_same_file_again_adds_nothing(self):
        file = self.backup(event(id="a"), event(id="b"))
        self.api("POST", "/api/import", file)
        again = self.api("POST", "/api/import", file).get_json()
        self.assertEqual((again["added"], again["updated"], again["skipped"]), (0, 2, 0))
        self.assertEqual(len(self.listed()), 2)

    def test_a_backup_brings_events_up_to_date_by_id(self):
        self.add(id="a", title="Old name")
        data = self.api("POST", "/api/import", self.backup(event(id="a", title="New name"))).get_json()
        self.assertEqual((data["added"], data["updated"]), (0, 1))
        self.assertEqual((self.listed()[0]["title"], self.listed()[0]["version"]), ("New name", 2))

    def test_what_cannot_be_read_in_a_backup_is_skipped_and_counted(self):
        file = self.backup(event(id="good"), event(id="bad-date", date="2027-02-30"), event(id="no title", title="x"), "not an event", event(), event(id="good"))
        data = self.api("POST", "/api/import", file).get_json()
        self.assertEqual((data["added"], data["skipped"]), (1, 5))
        self.assertEqual([e["id"] for e in self.listed()], ["good"])

    def test_a_backup_cannot_push_the_calendar_past_its_limit(self):
        with mock.patch("daybook.rules.MAX_EVENTS", 3):
            data = self.api("POST", "/api/import", self.backup(*[event(id=f"e{n}") for n in range(5)])).get_json()
        self.assertEqual((data["added"], data["skipped"]), (3, 2))
        self.assertEqual(len(self.listed()), 3)

    def test_a_file_that_is_not_a_backup_is_refused(self):
        for body in [{"events": "many"}, {"something": "else"}]:
            response = self.api("POST", "/api/import", body)
            self.assertEqual(response.status_code, 400)
            self.assertEqual(response.get_json(), {"error": "That is not a calendar backup."})

    def test_a_backup_only_ever_goes_into_your_own_calendar(self):
        alex = self.another_browser()
        self.register("alex", client=alex)
        self.api("POST", "/api/import", self.backup(event(id="a")), client=alex)
        self.assertEqual(self.listed(), [])

    # the edges

    def test_something_far_too_large_is_refused(self):
        huge = self.backup(*[event(id=f"e{n}", notes="x" * 500) for n in range(3000)])
        response = self.api("POST", "/api/import", huge)
        self.assertEqual(response.status_code, 413)
        self.assertEqual(self.listed(), [])

    def test_an_address_the_api_does_not_have_answers_in_json(self):
        response = self.api("GET", "/api/nothing-here")
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.get_json(), {"error": "There is nothing at that address."})

    def test_using_an_address_the_wrong_way_answers_in_json_too(self):
        response = self.api("DELETE", "/api/events")
        self.assertEqual(response.status_code, 405)
        self.assertEqual(response.get_json(), {"error": "That address cannot be used that way."})


if __name__ == "__main__":
    unittest.main()
