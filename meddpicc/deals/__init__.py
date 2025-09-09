# path: meddpicc/deals/__init__.py
from __future__ import annotations
from flask import Blueprint
bp = Blueprint("deals", __name__, url_prefix="/deals", template_folder="templates")
from . import routes  # noqa: E402
