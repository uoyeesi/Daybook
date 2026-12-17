"""The database file: bringing it up to date, and saving things together."""
import os
import sqlite3
import tempfile
import unittest

from daybook import database


class Database(unittest.TestCase):
    def setUp(self):
        handle, self.path = tempfile.mkstemp(suffix=".db")
        os.close(handle)
        self.addCleanup(self.remove_files)

    def remove_files(self):
        for ending in ("", "-wal", "-shm"):
            try:
                os.remove(self.path + ending)
            except OSError:
                pass        # not there, or Windows is still letting go of it

    def test_a_new_file_gets_every_step(self):
        self.assertEqual(database.migrate(self.path), len(database.MIGRATIONS))
        connection = database.connect(self.path)
        self.addCleanup(connection.close)
        tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        self.assertEqual(tables, {"users", "events", "sign_in_failures"})

    def test_bringing_it_up_to_date_twice_changes_nothing(self):
        database.migrate(self.path)
        connection = database.connect(self.path)
        connection.execute("INSERT INTO users (username, password_hash, session_token, created_at) VALUES ('kevin', 'x', 'y', 'z')")
        connection.close()

        self.assertEqual(database.migrate(self.path), len(database.MIGRATIONS))

        connection = database.connect(self.path)
        self.addCleanup(connection.close)
        self.assertEqual(connection.execute("SELECT COUNT(*) FROM users").fetchone()[0], 1)

    def test_a_step_that_fails_leaves_the_file_as_it_was(self):
        database.migrate(self.path)
        steps = database.MIGRATIONS + ["CREATE TABLE extra (id INTEGER); THIS IS NOT SQL;"]
        original, database.MIGRATIONS = database.MIGRATIONS, steps
        self.addCleanup(setattr, database, "MIGRATIONS", original)

        with self.assertRaises(sqlite3.Error):
            database.migrate(self.path)

        connection = database.connect(self.path)
        self.addCleanup(connection.close)
        self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], len(original))
        self.assertIsNone(connection.execute("SELECT name FROM sqlite_master WHERE name = 'extra'").fetchone())

    def test_names_are_the_same_whatever_their_capitals(self):
        database.migrate(self.path)
        connection = database.connect(self.path)
        self.addCleanup(connection.close)
        connection.execute("INSERT INTO users (username, password_hash, session_token, created_at) VALUES ('Kevin', 'x', 'y', 'z')")
        with self.assertRaises(sqlite3.IntegrityError):
            connection.execute("INSERT INTO users (username, password_hash, session_token, created_at) VALUES ('kevin', 'x', 'y', 'z')")

    def test_deleting_an_account_removes_its_events(self):
        database.migrate(self.path)
        connection = database.connect(self.path)
        self.addCleanup(connection.close)
        connection.execute("INSERT INTO users (id, username, password_hash, session_token, created_at) VALUES (1, 'kevin', 'x', 'y', 'z')")
        connection.execute("INSERT INTO events (user_id, id, title, date, updated_at) VALUES (1, 'a', 'Dentist', '2027-03-09', 'z')")
        connection.execute("DELETE FROM users WHERE id = 1")
        self.assertEqual(connection.execute("SELECT COUNT(*) FROM events").fetchone()[0], 0)

    def test_an_event_cannot_belong_to_nobody(self):
        database.migrate(self.path)
        connection = database.connect(self.path)
        self.addCleanup(connection.close)
        with self.assertRaises(sqlite3.IntegrityError):
            connection.execute("INSERT INTO events (user_id, id, title, date, updated_at) VALUES (99, 'a', 'Dentist', '2027-03-09', 'z')")

    def test_a_transaction_that_fails_saves_none_of_it(self):
        database.migrate(self.path)
        connection = database.connect(self.path)
        self.addCleanup(connection.close)
        with self.assertRaises(RuntimeError):
            with database.transaction(connection):
                connection.execute("INSERT INTO users (username, password_hash, session_token, created_at) VALUES ('kevin', 'x', 'y', 'z')")
                raise RuntimeError("something went wrong halfway")
        self.assertEqual(connection.execute("SELECT COUNT(*) FROM users").fetchone()[0], 0)

        with database.transaction(connection):
            connection.execute("INSERT INTO users (username, password_hash, session_token, created_at) VALUES ('kevin', 'x', 'y', 'z')")
        self.assertEqual(connection.execute("SELECT COUNT(*) FROM users").fetchone()[0], 1)


if __name__ == "__main__":
    unittest.main()
