"""An event is checked twice: by the page before it is sent, and by the server
when it arrives. The two are written in different languages, so this runs both
on the same events and makes sure they give the same answers, word for word.

It needs Node to run the page's half, and is skipped where Node is not installed.
"""
import json
import shutil
import subprocess
import unittest
from pathlib import Path

from daybook import rules

SCRIPT = Path(__file__).parent / "js" / "check_events.js"


def case(**changes) -> dict:
    return {"title": "Dentist", "date": "2027-03-09", "time": "09:30", "repeat": "none", "notes": "", **changes}


# What a form can send: text in every field.
CASES = [
    case(),
    case(time=""),
    case(title="  Dentist  "),
    case(title="Añiversario “quoted”"),
    case(title=""),
    case(title="   "),
    case(title="x" * 80),
    case(title="x" * 81),
    case(title="x" * 300),
    case(date=""),
    case(date="2027-02-28"),
    case(date="2027-02-29"),
    case(date="2028-02-29"),
    case(date="2027-02-30"),
    case(date="2027-04-31"),
    case(date="2027-13-01"),
    case(date="2027-00-10"),
    case(date="2027-3-9"),
    case(date="27-03-09"),
    case(date="2027-03-09T10:00"),
    case(date=" 2027-03-09"),
    case(time="00:00"),
    case(time="23:59"),
    case(time="24:00"),
    case(time="09:60"),
    case(time="9:30"),
    case(time="0930"),
    case(time="7pm"),
    case(title="", date="never", time="late"),
]


class SameRules(unittest.TestCase):
    def test_the_page_and_the_server_say_the_same_about_every_event(self):
        node = shutil.which("node")
        if node is None:
            self.skipTest("Node is not installed, so the page's half of the rules cannot be run here.")

        ran = subprocess.run([node, str(SCRIPT)], input=json.dumps(CASES), capture_output=True, text=True, encoding="utf-8", check=True)
        from_the_page = json.loads(ran.stdout)

        self.assertEqual(len(from_the_page), len(CASES))
        refused = 0
        for event, page in zip(CASES, from_the_page):
            _, server = rules.check_event(event)
            self.assertEqual(page, server, event)
            refused += bool(server)
        # Guard against a list that has quietly become all one kind.
        self.assertGreater(refused, 10)
        self.assertGreater(len(CASES) - refused, 5)


if __name__ == "__main__":
    unittest.main()
