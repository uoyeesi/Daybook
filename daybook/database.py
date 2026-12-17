"""The database: one SQLite file, opened once per request.

Changes to the tables are a list of numbered steps. The file remembers how many
it has had, so starting the app brings any database up to date and never runs a
step twice.
"""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager

from flask import Flask, current_app, g

MIGRATIONS = [
    # 1: accounts, their events, and wrong sign-in tries
    """
    CREATE TABLE users (
        id            INTEGER PRIMARY KEY,
        username      TEXT NOT NULL UNIQUE COLLATE NOCASE,
        password_hash TEXT NOT NULL,
        -- Changes when the password does, which signs out every other device.
        session_token TEXT NOT NULL,
        created_at    TEXT NOT NULL
    );

    CREATE TABLE events (
        user_id    INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
        id         TEXT NOT NULL,
        title      TEXT NOT NULL,
        date       TEXT NOT NULL,
        time       TEXT NOT NULL DEFAULT '',
        repeat     TEXT NOT NULL DEFAULT 'none',
        notes      TEXT NOT NULL DEFAULT '',
        -- Goes up by one on every change, so a device holding an old copy can be told.
        version    INTEGER NOT NULL DEFAULT 1,
        updated_at TEXT NOT NULL,
        PRIMARY KEY (user_id, id)
    ) WITHOUT ROWID;

    CREATE TABLE sign_in_failures (
        username TEXT NOT NULL COLLATE NOCASE,
        at       INTEGER NOT NULL
    );

    CREATE INDEX sign_in_failures_by_name ON sign_in_failures (username, at);
    """,
]


def connect(path: str) -> sqlite3.Connection:
    # isolation_level=None: nothing is held open behind our back. Each statement
    # is saved as it runs, and anything that must happen together uses transaction().
    connection = sqlite3.connect(path, isolation_level=None)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def migrate(path: str) -> int:
    """Applies the steps this database has not had yet. Returns its version."""
    connection = connect(path)
    try:
        connection.execute("PRAGMA journal_mode = WAL")
        version = connection.execute("PRAGMA user_version").fetchone()[0]
        for number, script in enumerate(MIGRATIONS[version:], start=version + 1):
            # The step and its number are saved together, or not at all.
            connection.executescript(f"BEGIN;\n{script}\nPRAGMA user_version = {number};\nCOMMIT;")
        return connection.execute("PRAGMA user_version").fetchone()[0]
    finally:
        connection.close()


def get_db() -> sqlite3.Connection:
    if "db" not in g:
        g.db = connect(current_app.config["DATABASE"])
    return g.db


@contextmanager
def transaction(connection: sqlite3.Connection):
    """Everything inside is saved together, or none of it is."""
    connection.execute("BEGIN IMMEDIATE")
    try:
        yield connection
    except BaseException:
        connection.execute("ROLLBACK")
        raise
    else:
        connection.execute("COMMIT")


def _close(_error=None) -> None:
    connection = g.pop("db", None)
    if connection is not None:
        connection.close()


def init_app(app: Flask) -> None:
    migrate(app.config["DATABASE"])
    app.teardown_appcontext(_close)
