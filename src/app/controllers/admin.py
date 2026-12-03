"""
CONTROLLER: admin manages users and courses
Owner: Noureen
Every route in this file starts with /admin
Its views go in src/app/templates/admin/
"""
from flask import Blueprint

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")