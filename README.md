# Daybook

A calendar with accounts. Your events are kept on a server instead of in one browser, so the same calendar shows up wherever you sign in. Written in Python with Flask and SQLite.

It is the back end for [the calendar on my website](https://uoyeesi.github.io/projects/calendar/index.html), which works United States holidays and stock market days out by rule and keeps your own events in the browser. Daybook is the same calendar with the events moved to a server.

![The calendar for December 2026, signed in as kevin, with a few events, the federal holidays, the stock market days and a list of what is coming up.](docs/calendar.png)

## Where it stands

It is finished and tested as something you run on your own computer. It is not hosted anywhere.

That matters for what it can do today. Two browsers on one computer share a calendar, and that is how the two-device behaviour is tested. Reaching it from a phone means putting it on a server with HTTPS, which is the next step and not part of this version. See [Before putting it online](#before-putting-it-online).

## What it does

- **Accounts.** Create one with a name and a password, sign in, sign out. Change your password, sign out everywhere at once, or delete the account and everything in it.
- **Your events on the server.** Add, change and delete them from the calendar page. Each one can repeat every week, month or year.
- **Two devices, one calendar.** A change made on one device shows on the other the next time its page is looked at.
- **No silent overwrites.** If two devices change the same event, the second one is told and shown the first one's change. Nothing is lost without someone choosing.
- **Holidays and market days.** Federal holidays, common observances, and the days the stock market is closed, closes early or has options expiring, all worked out by rule. For 2027 it also has the Federal Reserve's rate decisions and the jobs, CPI, PCE and first GDP reports, from the published schedules.
- **Moving in and out.** Load a backup file from the browser-only calendar to bring its events over. Save one to keep a copy. Export an .ics file for Outlook, Google Calendar or Apple Calendar.

## Run it

You need Python 3.12 or newer and Git.

On Windows, in Command Prompt or PowerShell:

```
git clone https://github.com/uoyeesi/Daybook.git
cd Daybook
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m flask --app daybook run
```

On macOS or Linux:

```
git clone https://github.com/uoyeesi/Daybook.git
cd Daybook
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m flask --app daybook run
```

Then open http://127.0.0.1:5000 and create an account. Ctrl+C stops it.

The first start creates an `instance` folder holding the database and the key that signs the sign-in cookie. Git ignores that folder. Deleting it starts again from nothing.

To see two devices at work, sign in to the same account in a second browser, or in a private window, and change something in one of them.

### Bringing events over from the browser calendar

1. On [the calendar on the website](https://uoyeesi.github.io/projects/calendar/index.html), choose **Save a backup file**.
2. In Daybook, choose **Load a backup file** and pick that file.

Loading the same file twice adds nothing the second time. Events are matched by their id.

## Tests

```
.venv\Scripts\python -m unittest
node tests/js/test_calendar_rules.js
```

(On macOS or Linux, `.venv/bin/python -m unittest`.)

The Python tests need nothing beyond Flask. The second command needs [Node](https://nodejs.org) and nothing installed with it.

| Tests | What they check |
| --- | --- |
| `tests/test_rules.py` | What counts as a valid event, name and password. No app and no database. |
| `tests/test_database.py` | Bringing the database up to date, and saving things together or not at all. |
| `tests/test_accounts.py` | Creating an account, signing in, the lock after wrong tries, cookies, passwords, deleting an account. |
| `tests/test_events_api.py` | The API: adding, changing, two devices in conflict, one person never reaching another's events, backup files. |
| `tests/test_pages.py` | The pages, and the headers every answer carries. |
| `tests/test_same_rules.py` | The page and the server check an event in two languages. This runs both on the same events and compares the answers word for word. Skipped where Node is not installed. |
| `tests/js/test_calendar_rules.js` | The dates. Federal holidays against the published federal schedules, stock market days against the exchange's own calendar, and every year from 2021 to 2100 for the rules that must always hold. |

Each Python test starts the real app on an empty, throwaway database and talks to it the way a browser would. The same tests run on every push, in GitHub Actions.

## How it is put together

| File | What it is for |
| --- | --- |
| `daybook/__init__.py` | Builds the app and its settings. Start here. |
| `daybook/rules.py` | What is valid. Plain Python, with no Flask and no database in it. |
| `daybook/database.py` | The SQLite file, and the numbered steps that bring it up to date. |
| `daybook/security.py` | Who is signed in, and the checks every request goes through. |
| `daybook/accounts.py` | Creating an account, signing in and out, looking after it. |
| `daybook/events.py` | The API the calendar page talks to. |
| `daybook/pages.py` | The calendar page itself. |
| `daybook/static/calendar-rules.js` | The dates and the holiday rules. No page and no server in it, so it runs under Node for its tests. |
| `daybook/static/calendar-page.js` | Draws the month and talks to the API. |

## Decisions worth pointing out

**Each event has a version number.** Changing an event sends back the number it had when it was fetched. If the number on the server has moved on, another device changed it first, and the server answers with the latest copy instead of overwriting it. The page keeps what was typed and lets the person choose.

**The page makes up an event's id, not the server.** So if a request is sent twice, after a dropped connection for instance, the second one is recognised and nothing is added twice. It is also why loading the same backup file again changes nothing.

**Every query names the signed-in account.** An id that belongs to someone else is not refused, it is simply not found. There is no separate "is this yours?" check that could be forgotten somewhere.

**Passwords are stored as slow hashes** (scrypt), never as typed. Signing in does the same work whether the name exists or not, and gives the same message whether the name or the password was wrong.

**Changing a password signs out every other device.** Each account carries a token, and each sign-in cookie carries a copy. A new password means a new token, so old cookies stop matching.

**Anything that changes something needs a token from the page.** A page from this app carries a secret, and a form or an API call must send it back. Another website cannot read it, so it cannot make requests on someone's behalf.

**No script or style is written into a page.** The browser is told to run only files from this app (a Content Security Policy with no exceptions), and a test checks that no page breaks that rule.

**A day is plain text, `2027-03-09`, never a moment in time.** So a time zone or a clock change cannot move an event onto the wrong day.

**Flask is the only thing to install.** Sign-in, the token check and the database layer are a few short files using Python's own `sqlite3` and `secrets`, rather than three more libraries. For an app this small that keeps every moving part readable in one sitting.

## Settings

| Set this | To do this |
| --- | --- |
| `DAYBOOK_REGISTRATION=closed` | Stop new accounts being created from the page. |
| `DAYBOOK_HTTPS=1` | Send the sign-in cookie only over HTTPS. Set it once the app is behind HTTPS. |
| `DAYBOOK_SECRET_KEY` | Use this key to sign cookies instead of the one in the `instance` folder. |

With registration closed, an account can still be made from the command line:

```
.venv\Scripts\python -m flask --app daybook add-user kevin
```

## Limits

- **There is no password reset.** The app keeps no email address, so it has no way to check who is asking. A forgotten password means a new account.
- **The lock after five wrong tries is per name.** Someone who knows your name can keep it locked by guessing wrong on purpose. The other choice, no lock, lets them guess without limit.
- **Changes need the server.** If it cannot be reached, the page says so and keeps what you typed. It does not queue changes for later.
- **Another device's change appears when the page is next looked at,** not the instant it happens.
- **United States holidays only, for 2021 to 2100.** Holidays that follow the moon, such as Easter, are not shown.
- **The Fed and report dates are a list, and lists go stale.** They are loaded for 2027, as the Federal Reserve, the Bureau of Labor Statistics and the Bureau of Economic Analysis published them on December 16, 2026, and any of them can change after that. A later year has to be added by hand, in `SCHEDULE` in `daybook/static/calendar-rules.js`. Until it is, the calendar says when a month lies outside what is loaded.
- **Not every market day can be on a calendar.** Company earnings are not, because each company sets and moves its own dates. Nor are closures nobody planned, such as a day of mourning. It shows when things happen, not what to do about them.
- **Nobody else has reviewed its security.** The checks above are tested, but that is not the same as an independent review.

## Before putting it online

`flask run` starts Flask's development server, which is meant for your own computer. To host Daybook for real it would need, at least:

1. A production server in front of the app, such as Waitress or Gunicorn.
2. HTTPS, with `DAYBOOK_HTTPS=1` set. Without HTTPS, passwords and cookies cross the network readable.
3. Somewhere durable for the `instance` folder, and backups of it.
4. A decision about who may register: `DAYBOOK_REGISTRATION=closed` and `add-user` for a private calendar.

## Licence

MIT. See [LICENSE](LICENSE). The typeface is Fira Sans, under the SIL Open Font License; see `daybook/static/fonts/OFL.txt`.
