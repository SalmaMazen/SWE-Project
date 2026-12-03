"""
CONTROLLER: courses, join codes, enrollments
Owner: Noureen
Every route in this file starts with /courses
Its views go in src/app/templates/courses/
"""
from flask import Blueprint

courses_bp = Blueprint("courses", __name__, url_prefix="/courses")