"""The calendar page itself. Its events arrive afterwards, through the API."""
from __future__ import annotations

from flask import Blueprint, render_template

from . import rules
from .security import login_required

bp = Blueprint("pages", __name__)


@bp.get("/")
@login_required
def calendar():
    return render_template("calendar.html", first_year=rules.FIRST_YEAR, last_year=rules.LAST_YEAR)
