"""
CONTROLLER: results page after submitting
Owner: Salma
Every route in this file starts with /results
Its views go in src/app/templates/results/
"""
from flask import Blueprint

results_bp = Blueprint("results", __name__, url_prefix="/results")