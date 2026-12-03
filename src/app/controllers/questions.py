"""
CONTROLLER: question bank
Owner: Nancy
Every route in this file starts with /questions
Its views go in src/app/templates/questions/
"""
from flask import Blueprint

questions_bp = Blueprint("questions", __name__, url_prefix="/questions")