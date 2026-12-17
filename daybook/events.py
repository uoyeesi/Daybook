"""The events of whoever is signed in, as a small JSON API.

    GET    /api/events          every event
    POST   /api/events          add one
    PUT    /api/events/<id>     change one
    DELETE /api/events/<id>     remove one
    POST   /api/import          bring in a backup file

Every query names the signed-in account, so one person's requests can never
reach another person's events: an id that belongs to someone else is simply
not found.
"""
from __future__ import annotations

import secrets

from flask import Blueprint, abort, g, jsonify, request

from . import clock, rules
from .database import get_db, transaction
from .security import login_required

bp = Blueprint("events", __name__, url_prefix="/api")

_FIELDS = ("id", "title", "date", "time", "repeat", "notes", "version")
_SELECT = "SELECT id, title, date, time, repeat, notes, version FROM events WHERE user_id = ?"


def _public(row) -> dict:
    return {name: row[name] for name in _FIELDS}


def _everything(connection, user_id: int) -> list[dict]:
    rows = connection.execute(_SELECT + " ORDER BY date, time, title, id", (user_id,)).fetchall()
    return [_public(row) for row in rows]


def _find(connection, user_id: int, event_id: str):
    return connection.execute(_SELECT + " AND id = ?", (user_id, event_id)).fetchone()


def _body() -> dict:
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        abort(400, description="Send the event as JSON.")
    return data


@bp.get("/events")
@login_required
def list_events():
    return jsonify(events=_everything(get_db(), g.user["id"]))


@bp.post("/events")
@login_required
def add_event():
    data = _body()
    event, problems = rules.check_event(data)
    # The page makes up the id, so sending the same event twice (a retry after
    # a dropped connection, say) is noticed instead of adding it twice.
    event_id = data.get("id") or "e" + secrets.token_hex(8)
    if not problems and not rules.is_event_id(event_id):
        problems = {"id": "That is not a usable id."}
    if problems:
        return jsonify(error="Check the marked fields.", fields=problems), 400

    connection, user_id = get_db(), g.user["id"]
    with transaction(connection):
        existing = _find(connection, user_id, event_id)
        if existing is not None:
            return jsonify(error="That event is already saved.", event=_public(existing)), 409
        count = connection.execute("SELECT COUNT(*) FROM events WHERE user_id = ?", (user_id,)).fetchone()[0]
        if count >= rules.MAX_EVENTS:
            return jsonify(error=f"The calendar is full: it holds up to {rules.MAX_EVENTS} events."), 400
        connection.execute(
            "INSERT INTO events (user_id, id, title, date, time, repeat, notes, version, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?)",
            (user_id, event_id, event["title"], event["date"], event["time"], event["repeat"], event["notes"], clock.stamp()),
        )
    return jsonify(event=_public(_find(connection, user_id, event_id))), 201


@bp.put("/events/<event_id>")
@login_required
def change_event(event_id: str):
    data = _body()
    event, problems = rules.check_event(data)
    if problems:
        return jsonify(error="Check the marked fields.", fields=problems), 400
    version = data.get("version")
    if not isinstance(version, int) or isinstance(version, bool):
        return jsonify(error="Send the version of the event you are changing."), 400

    connection, user_id = get_db(), g.user["id"]
    with transaction(connection):
        current = _find(connection, user_id, event_id)
        if current is None:
            return jsonify(error="That event is not here. It may have been deleted on another device."), 404
        if current["version"] != version:
            # Someone changed it since this copy was fetched. Hand back the
            # latest instead of quietly overwriting their change.
            return jsonify(error="That event was changed on another device.", event=_public(current)), 409
        connection.execute(
            "UPDATE events SET title = ?, date = ?, time = ?, repeat = ?, notes = ?, version = version + 1, updated_at = ? "
            "WHERE user_id = ? AND id = ?",
            (event["title"], event["date"], event["time"], event["repeat"], event["notes"], clock.stamp(), user_id, event_id),
        )
    return jsonify(event=_public(_find(connection, user_id, event_id)))


@bp.delete("/events/<event_id>")
@login_required
def remove_event(event_id: str):
    cursor = get_db().execute("DELETE FROM events WHERE user_id = ? AND id = ?", (g.user["id"], event_id))
    if cursor.rowcount == 0:
        return jsonify(error="That event is not here. It may have been deleted on another device."), 404
    return "", 204


@bp.post("/import")
@login_required
def import_events():
    """Brings in the events of a backup file. Loading the same file twice
    changes nothing the second time, because events are matched by their id."""
    items = _body().get("events")
    if not isinstance(items, list):
        return jsonify(error="That is not a calendar backup."), 400

    connection, user_id = get_db(), g.user["id"]
    added = updated = skipped = 0
    with transaction(connection):
        known = {row[0] for row in connection.execute("SELECT id FROM events WHERE user_id = ?", (user_id,))}
        seen: set[str] = set()
        for raw in items:
            event, problems = rules.check_event(raw)
            event_id = raw.get("id") if isinstance(raw, dict) else None
            if problems or not rules.is_event_id(event_id) or event_id in seen:
                skipped += 1
                continue
            seen.add(event_id)
            values = (event["title"], event["date"], event["time"], event["repeat"], event["notes"], clock.stamp(), user_id, event_id)
            if event_id in known:
                connection.execute(
                    "UPDATE events SET title = ?, date = ?, time = ?, repeat = ?, notes = ?, version = version + 1, updated_at = ? "
                    "WHERE user_id = ? AND id = ?", values)
                updated += 1
            elif len(known) >= rules.MAX_EVENTS:
                skipped += 1
            else:
                connection.execute(
                    "INSERT INTO events (title, date, time, repeat, notes, updated_at, user_id, id, version) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1)", values)
                known.add(event_id)
                added += 1
    return jsonify(added=added, updated=updated, skipped=skipped, events=_everything(connection, user_id))
