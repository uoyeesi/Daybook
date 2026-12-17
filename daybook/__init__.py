"""Daybook: a calendar with accounts.

Events are kept on the server instead of in one browser, so the same calendar
shows up wherever you sign in.

    flask --app daybook run

starts it. Everything the app needs is set up here, in create_app.
"""
from __future__ import annotations

import mimetypes
import os
import secrets
from datetime import timedelta
from pathlib import Path

from flask import Flask

from . import accounts, database, events, pages, security


# What kind of file each of these is. Windows keeps its own list, and on some
# machines that list calls a .js file plain text. A browser that has been told
# not to guess (see security.py) would then refuse to run the calendar's
# scripts. So the app says what its own files are instead of asking the computer.
FILE_TYPES = {
    ".js": "text/javascript",
    ".css": "text/css",
    ".svg": "image/svg+xml",
    ".woff2": "font/woff2",
}


def create_app(config: dict | None = None, instance_path: str | None = None) -> Flask:
    """Builds the app. Tests pass their own settings and a throwaway folder."""
    for ending, kind in FILE_TYPES.items():
        mimetypes.add_type(kind, ending)

    app = Flask(__name__, instance_relative_config=True, instance_path=instance_path)
    instance = Path(app.instance_path)
    instance.mkdir(parents=True, exist_ok=True)

    app.config.from_mapping(
        DATABASE=str(instance / "daybook.db"),
        # Anyone who can reach the app may create an account, unless this is closed.
        REGISTRATION_OPEN=os.environ.get("DAYBOOK_REGISTRATION", "open").lower() != "closed",
        # The sign-in cookie: scripts cannot read it, and other sites cannot send it.
        SESSION_COOKIE_NAME="daybook",
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        # Set DAYBOOK_HTTPS=1 once the app is served over HTTPS, so the cookie
        # is never sent over a plain connection.
        SESSION_COOKIE_SECURE=os.environ.get("DAYBOOK_HTTPS", "") == "1",
        PERMANENT_SESSION_LIFETIME=timedelta(days=30),
        # Nothing this app accepts is large; refuse anything that is.
        MAX_CONTENT_LENGTH=1024 * 1024,
        PASSWORD_HASH_METHOD="scrypt",
    )
    if config:
        app.config.update(config)

    if not app.config.get("SECRET_KEY"):
        app.config["SECRET_KEY"] = os.environ.get("DAYBOOK_SECRET_KEY") or _stored_secret(instance)

    database.init_app(app)
    security.init_app(app)
    accounts.init_app(app)
    app.register_blueprint(accounts.bp)
    app.register_blueprint(events.bp)
    app.register_blueprint(pages.bp)
    return app


def _stored_secret(instance: Path) -> str:
    """The key that signs the sign-in cookie.

    It is made once, on first start, and kept in the instance folder, which is
    never committed. Deleting the file signs everyone out.
    """
    path = instance / "secret_key"
    if not path.exists():
        # 0o600: only the account running the app may read it (ignored on Windows).
        handle = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(handle, "w", encoding="ascii") as file:
            file.write(secrets.token_hex(32))
    return path.read_text(encoding="ascii").strip()
