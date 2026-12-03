"""
CONTROLLER: student dashboard
Owner: Salma
Every route in this file starts with /dashboard
Its views go in src/app/templates/dashboard/
"""
from flask import Blueprint

dashboard_bp = Blueprint("dashboard", __name__, url_prefix="/dashboard")