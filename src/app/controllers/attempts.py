"""
CONTROLLER: taking a quiz, autosave, submit
Owner: Salma
Every route in this file starts with /attempts
Its views go in src/app/templates/attempts/
"""
from flask import Blueprint

attempts_bp = Blueprint("attempts", __name__, url_prefix="/attempts")