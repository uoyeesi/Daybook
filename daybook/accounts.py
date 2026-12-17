"""Accounts: creating one, signing in and out, and looking after it."""
from __future__ import annotations

import secrets
import sqlite3

import click
from flask import Blueprint, current_app, flash, g, redirect, render_template, request, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from . import clock, rules, security
from .database import get_db, transaction

# cli_group=None puts the command at the top level: "flask --app daybook add-user".
bp = Blueprint("accounts", __name__, cli_group=None)

MAX_FAILURES = 5            # wrong tries allowed for one name ...
FAILURE_WINDOW = 15 * 60    # ... in this many seconds


def _hash(password: str) -> str:
    return generate_password_hash(password, method=current_app.config["PASSWORD_HASH_METHOD"])


def _decoy_hash() -> str:
    """A hash to compare against when the name does not exist. See verify()."""
    kept = current_app.extensions.setdefault("daybook", {})
    if "decoy" not in kept:
        kept["decoy"] = _hash(secrets.token_hex(16))
    return kept["decoy"]


def init_app(app) -> None:
    # Made at start-up, so the first wrong name does not take longer than the rest.
    with app.app_context():
        _decoy_hash()


def create_user(connection: sqlite3.Connection, username: str, password: str):
    """Adds an account. Returns it, or None when the name is already taken."""
    try:
        cursor = connection.execute(
            "INSERT INTO users (username, password_hash, session_token, created_at) VALUES (?, ?, ?, ?)",
            (username, _hash(password), secrets.token_urlsafe(24), clock.stamp()),
        )
    except sqlite3.IntegrityError:
        return None
    return connection.execute(
        "SELECT id, username, session_token FROM users WHERE id = ?", (cursor.lastrowid,)
    ).fetchone()


def verify(connection: sqlite3.Connection, username: str, password: str):
    """Returns the account when the name and password match, otherwise None."""
    user = connection.execute(
        "SELECT id, username, password_hash, session_token FROM users WHERE username = ?", (username,)
    ).fetchone()
    # The slow comparison runs whether or not the name exists, so the time
    # taken does not give away which names have accounts.
    matches = check_password_hash(user["password_hash"] if user else _decoy_hash(), password)
    return user if user is not None and matches else None


def _locked_out(connection: sqlite3.Connection, username: str) -> bool:
    since = clock.seconds() - FAILURE_WINDOW
    connection.execute("DELETE FROM sign_in_failures WHERE at <= ?", (since,))
    tries = connection.execute(
        "SELECT COUNT(*) FROM sign_in_failures WHERE username = ? AND at > ?", (username, since)
    ).fetchone()[0]
    return tries >= MAX_FAILURES


def _new_token(connection: sqlite3.Connection, user_id: int):
    """Gives the account a new token, which signs out every device holding the old one."""
    connection.execute("UPDATE users SET session_token = ? WHERE id = ?", (secrets.token_urlsafe(24), user_id))
    return connection.execute("SELECT id, username, session_token FROM users WHERE id = ?", (user_id,)).fetchone()


@bp.route("/sign-in", methods=["GET", "POST"])
def sign_in():
    if g.user is not None:
        return redirect(url_for("pages.calendar"))

    name, problem, status = "", None, 200
    target = security.safe_next(request.values.get("next"))
    if request.method == "POST":
        name = request.form.get("username", "").strip()[:60]
        password = request.form.get("password", "")
        connection = get_db()
        if not name or not password:
            problem, status = "Enter your name and your password.", 400
        elif _locked_out(connection, name):
            problem, status = "Too many wrong tries for that name. Wait 15 minutes, then try again.", 429
        else:
            user = verify(connection, name, password)
            if user is None:
                connection.execute("INSERT INTO sign_in_failures (username, at) VALUES (?, ?)", (name, clock.seconds()))
                # The same words whether the name or the password was wrong.
                problem, status = "That name and password do not match.", 401
            else:
                connection.execute("DELETE FROM sign_in_failures WHERE username = ?", (name,))
                security.sign_in(user)
                return redirect(target or url_for("pages.calendar"))
    return render_template("sign_in.html", name=name, problem=problem, next=target), status


@bp.route("/register", methods=["GET", "POST"])
def register():
    if g.user is not None:
        return redirect(url_for("pages.calendar"))
    if not current_app.config["REGISTRATION_OPEN"]:
        return render_template("closed.html"), 403

    name, problems = "", {}
    if request.method == "POST":
        name = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        problem = rules.check_username(name)
        if problem:
            problems["username"] = problem
        problem = rules.check_password(password, name)
        if problem:
            problems["password"] = problem
        elif password != request.form.get("again", ""):
            problems["again"] = "The two passwords are not the same."
        if not problems:
            user = create_user(get_db(), name, password)
            if user is None:
                problems["username"] = "That name is taken. Choose another."
            else:
                security.sign_in(user)
                flash("Your account is ready.")
                return redirect(url_for("pages.calendar"))
    return render_template("register.html", name=name, problems=problems), 400 if problems else 200


@bp.post("/sign-out")
def sign_out():
    security.sign_out()
    flash("You are signed out.")
    return redirect(url_for("accounts.sign_in"))


def _account_page(problems: dict | None = None):
    count = get_db().execute("SELECT COUNT(*) FROM events WHERE user_id = ?", (g.user["id"],)).fetchone()[0]
    return render_template("account.html", event_count=count, problems=problems or {}), 400 if problems else 200


@bp.get("/account")
@security.login_required
def account():
    return _account_page()


@bp.post("/account/password")
@security.login_required
def change_password():
    connection = get_db()
    problems = {}
    if verify(connection, g.user["username"], request.form.get("current", "")) is None:
        problems["current"] = "That is not your current password."
    new = request.form.get("new", "")
    problem = rules.check_password(new, g.user["username"])
    if problem:
        problems["new"] = problem
    elif new != request.form.get("again", ""):
        problems["again"] = "The two new passwords are not the same."
    if problems:
        return _account_page(problems)

    with transaction(connection):
        connection.execute("UPDATE users SET password_hash = ? WHERE id = ?", (_hash(new), g.user["id"]))
        user = _new_token(connection, g.user["id"])
    security.sign_in(user)      # this device stays signed in, with the new token
    flash("Your password is changed. Every other device has been signed out.")
    return redirect(url_for("accounts.account"))


@bp.post("/account/sign-out-everywhere")
@security.login_required
def sign_out_everywhere():
    _new_token(get_db(), g.user["id"])
    security.sign_out()
    flash("You are signed out on every device.")
    return redirect(url_for("accounts.sign_in"))


@bp.post("/account/delete")
@security.login_required
def delete_account():
    connection = get_db()
    if verify(connection, g.user["username"], request.form.get("password", "")) is None:
        return _account_page({"delete": "That is not your password, so nothing was deleted."})
    with transaction(connection):
        # The account's events go with it: the table is set up to remove them.
        connection.execute("DELETE FROM users WHERE id = ?", (g.user["id"],))
        connection.execute("DELETE FROM sign_in_failures WHERE username = ?", (g.user["username"],))
    security.sign_out()
    flash("Your account and its events are deleted.")
    return redirect(url_for("accounts.sign_in"))


@bp.cli.command("add-user")
@click.argument("username")
@click.password_option()
def add_user(username: str, password: str) -> None:
    """Create an account from the command line.

    Useful when registration is closed: DAYBOOK_REGISTRATION=closed.
    """
    problem = rules.check_username(username) or rules.check_password(password, username)
    if problem:
        raise click.ClickException(problem)
    if create_user(get_db(), username, password) is None:
        raise click.ClickException("That name is taken.")
    click.echo(f"Created the account {username}.")
