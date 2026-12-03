"""
CONTROLLER: register, login, logout, profile
Owner: Noureen
Every route in this file starts with /auth
Its views (HTML pages) go in src/app/templates/auth/
"""
from flask import Blueprint

# Blueprint("name", __name__, url_prefix="/...")
#   "name"      -> used in links, eg. url_for("auth.login")
#   __name__    -> tells Flask where this file is
#   url_prefix  -> added to the start of every route in this file
auth_bp = Blueprint("auth", __name__, url_prefix="/auth")