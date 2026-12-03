"""
CONTROLLER: quiz builder and publishing
Owner: Nancy
Every route in this file starts with /quizzes
Its views go in src/app/templates/quizzes/
"""
from flask import Blueprint

quizzes_bp = Blueprint("quizzes", __name__, url_prefix="/quizzes")