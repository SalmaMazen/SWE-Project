"""
CONTROLLER: quiz statistics and CSV export
Owner: Salma
Every route in this file starts with /stats
Its views go in src/app/templates/stats/
"""
from flask import Blueprint

stats_bp = Blueprint("stats", __name__, url_prefix="/stats")