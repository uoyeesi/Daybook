"""The rules by themselves: no app, no database."""
import unittest

from daybook import rules


class EventRules(unittest.TestCase):
    def good(self, **changes):
        return {"title": "Dentist", "date": "2027-03-09", "time": "09:30", "repeat": "none", "notes": "Bring the form.", **changes}

    def problems(self, **changes):
        event, problems = rules.check_event(self.good(**changes))
        self.assertIsNone(event)
        return problems

    def test_a_complete_event_is_accepted_as_it_is(self):
        event, problems = rules.check_event(self.good())
        self.assertEqual(problems, {})
        self.assertEqual(event, self.good())

    def test_text_is_trimmed_and_unknown_fields_are_dropped(self):
        event, _ = rules.check_event(self.good(title="  Dentist ", notes=" Bring the form.\n", colour="red", id="abc"))
        self.assertEqual(event, self.good())

    def test_time_repeat_and_notes_may_be_left_out(self):
        event, problems = rules.check_event({"title": "Dentist", "date": "2027-03-09"})
        self.assertEqual(problems, {})
        self.assertEqual(event, {"title": "Dentist", "date": "2027-03-09", "time": "", "repeat": "none", "notes": ""})

    def test_a_name_is_needed_and_has_a_limit(self):
        self.assertEqual(self.problems(title="   "), {"title": "Give the event a name."})
        self.assertEqual(self.problems(title=None), {"title": "Give the event a name."})
        self.assertEqual(self.problems(title="x" * 81), {"title": "Keep the name to 80 characters or fewer."})
        self.assertEqual(rules.check_event(self.good(title="x" * 80))[1], {})

    def test_the_date_must_be_a_real_day(self):
        for bad in ["", None, "2027-02-30", "2027-13-01", "2027-3-9", "27-03-09", "2027-03-09T10:00", 20270309, "tomorrow"]:
            self.assertEqual(self.problems(date=bad), {"date": "Choose a date."}, bad)
        self.assertEqual(rules.check_event(self.good(date="2028-02-29"))[1], {})

    def test_the_date_must_be_in_the_years_the_calendar_covers(self):
        self.assertEqual(self.problems(date="2020-12-31"), {"date": "Choose a date between 2021 and 2100."})
        self.assertEqual(self.problems(date="2101-01-01"), {"date": "Choose a date between 2021 and 2100."})
        self.assertEqual(rules.check_event(self.good(date="2021-01-01"))[1], {})
        self.assertEqual(rules.check_event(self.good(date="2100-12-31"))[1], {})

    def test_the_time_is_a_clock_time_or_empty(self):
        for bad in ["9:30", "24:00", "09:60", "0930", "morning", 930]:
            self.assertIn("time", self.problems(time=bad), bad)
        for fine in ["", None, "00:00", "23:59"]:
            self.assertEqual(rules.check_event(self.good(time=fine))[1], {}, fine)

    def test_digits_from_other_scripts_are_not_read_as_dates_or_times(self):
        self.assertIn("date", self.problems(date="２０２７-03-09"))        # full-width digits
        self.assertIn("time", self.problems(time="0٩:30"))               # an Arabic-Indic nine

    def test_repeat_is_one_of_four_choices(self):
        self.assertIn("repeat", self.problems(repeat="daily"))
        self.assertIn("repeat", self.problems(repeat=None))
        for fine in rules.REPEATS:
            self.assertEqual(rules.check_event(self.good(repeat=fine))[1], {})

    def test_notes_have_a_limit(self):
        self.assertEqual(self.problems(notes="x" * 501), {"notes": "Keep the notes to 500 characters or fewer."})
        self.assertIn("notes", self.problems(notes=["a", "list"]))
        self.assertEqual(rules.check_event(self.good(notes="x" * 500))[1], {})

    def test_every_problem_is_reported_at_once(self):
        _, problems = rules.check_event({"title": "", "date": "never", "time": "late", "repeat": "often"})
        self.assertEqual(sorted(problems), ["date", "repeat", "time", "title"])

    def test_anything_that_is_not_a_set_of_fields_is_refused(self):
        for bad in [None, "Dentist", 7, ["Dentist", "2027-03-09"]]:
            event, problems = rules.check_event(bad)
            self.assertIsNone(event)
            self.assertIn("event", problems)

    def test_ids_are_short_and_plain(self):
        for fine in ["a", "e1abc-DEF_9", "x" * 40]:
            self.assertTrue(rules.is_event_id(fine), fine)
        for bad in ["", "x" * 41, "has space", "semi;colon", "../etc", None, 12]:
            self.assertFalse(rules.is_event_id(bad), bad)


class AccountRules(unittest.TestCase):
    def test_names(self):
        for fine in ["kev", "kevin", "Kevin.S", "k-s_1", "9lives", "x" * 30]:
            self.assertIsNone(rules.check_username(fine), fine)
        for bad in ["", "ke", "x" * 31, None]:
            self.assertEqual(rules.check_username(bad), "Choose a name of 3 to 30 characters.", bad)
        for bad in ["kev in", "kevin!", ".kevin", "-kevin", "kévin", "kevin@home"]:
            self.assertIn("Use only letters", rules.check_username(bad), bad)

    def test_passwords_only_need_to_be_long_enough(self):
        self.assertIsNone(rules.check_password("correct horse battery"))
        self.assertIsNone(rules.check_password("aaaaaaaaaa"))
        self.assertEqual(rules.check_password("short"), "Use at least 10 characters.")
        self.assertEqual(rules.check_password(None), "Use at least 10 characters.")
        self.assertIn("200 characters", rules.check_password("x" * 201))

    def test_a_password_may_not_be_the_name(self):
        self.assertIn("different from your name", rules.check_password("KevinSokoli", "kevinsokoli"))
        self.assertIsNone(rules.check_password("kevinsokoli1", "kevinsokoli"))


if __name__ == "__main__":
    unittest.main()
