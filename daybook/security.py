"""Who is signed in, and the checks every request goes through."""
from __future__ import annotations

import hmac
import secrets
from functools import wraps

from flask import Flask, abort, g, jsonify, redirect, render_template, request, session, url_for
from werkzeug.exceptions import HTTPException

from .database import get_db

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}

# What the browser is told about pages from this app: load nothing from
# anywhere else, run no script written into a page, and never show the app
# inside another site's frame.
CONTENT_SECURITY_POLICY = "; ".join([
    "default-src 'self'",
    "img-src 'self' data:",
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "frame-ancestors 'none'",
])

# What to say when something goes wrong, in the app's own words.
MESSAGES = {
    400: "That did not work. Reload the page and try again.",
    403: "That is not allowed.",
    404: "That page is not here.",
    405: "That page cannot be used that way.",
    413: "That is too large to send.",
    429: "Too many tries. Wait a few minutes, then try again.",
}
API_MESSAGES = {**MESSAGES, 404: "There is nothing at that address.", 405: "That address cannot be used that way."}


def is_api_request() -> bool:
    return request.path.startswith("/api/")


def csrf_token() -> str:
    """A secret this browser gets from our pages and must send back with any
    request that changes something. Another site cannot read it, so another
    site cannot make that request on someone's behalf."""
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(32)
    return session["csrf"]


def sign_in(user) -> None:
    # Start again from nothing, so whatever was in the cookie before signing
    # in cannot carry over into the signed-in session.
    session.clear()
    session.permanent = True
    session["user_id"] = user["id"]
    session["token"] = user["session_token"]


def sign_out() -> None:
    session.clear()


def login_required(view):
    """Pages send a visitor to sign in. The API just says no, in JSON."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None:
            if is_api_request():
                return jsonify(error="Sign in first."), 401
            target = request.full_path if request.query_string else request.path
            return redirect(url_for("accounts.sign_in", next=target))
        return view(*args, **kwargs)
    return wrapped


def safe_next(target: object) -> str | None:
    """After signing in, only ever send someone to a page of this app."""
    if isinstance(target, str) and target.startswith("/") and not target.startswith("//") and "\\" not in target:
        return target
    return None


def _load_user() -> None:
    g.user = None
    if request.endpoint == "static":
        return
    user_id = session.get("user_id")
    if user_id is None:
        return
    user = get_db().execute(
        "SELECT id, username, session_token FROM users WHERE id = ?", (user_id,)
    ).fetchone()
    # The cookie must carry the account's current token. Changing the password
    # changes the token, which is how other devices get signed out.
    if user is not None and hmac.compare_digest(user["session_token"], str(session.get("token", ""))):
        g.user = user
    else:
        session.clear()


def _check_csrf() -> None:
    if request.method in SAFE_METHODS:
        return
    sent = request.headers.get("X-CSRF-Token") or request.form.get("csrf_token", "")
    expected = session.get("csrf", "")
    if not expected or not hmac.compare_digest(str(sent), expected):
        abort(400, description="This page was open too long, or the request did not come from it. Reload the page and try again.")


def _add_headers(response):
    response.headers.setdefault("Content-Security-Policy", CONTENT_SECURITY_POLICY)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "same-origin")
    if request.endpoint != "static":
        # Pages and answers hold someone's calendar. Do not let a browser keep
        # copies that the Back button could show after signing out.
        response.headers["Cache-Control"] = "no-store"
    return response


def _handle_error(error: HTTPException):
    code = error.code or 500
    # A message this app wrote for the occasion beats the general one for the code.
    written_here = bool(error.description) and error.description != type(error).description
    if is_api_request():
        message = error.description if written_here else API_MESSAGES.get(code, "That did not work.")
        return jsonify(error=message), code
    message = error.description if written_here else MESSAGES.get(code, "Something went wrong.")
    return render_template("error.html", code=code, message=message), code


def init_app(app: Flask) -> None:
    app.before_request(_load_user)
    app.before_request(_check_csrf)
    app.after_request(_add_headers)
    app.register_error_handler(HTTPException, _handle_error)

    @app.context_processor
    def _for_templates():
        return {
            "csrf_token": csrf_token,
            "current_user": g.get("user"),
            "registration_open": app.config["REGISTRATION_OPEN"],
        }
