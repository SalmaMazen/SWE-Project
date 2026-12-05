"""
The application factory.

create_app() builds the Flask app step by step:
  1. load the settings (config.py)
  2. connect the extensions (database, login)
  3. register every controller (blueprint)
  4. create the database tables
Tests can call create_app(TestConfig) to get a separate test app.
"""
from flask import Flask, render_template, redirect, url_for
from flask_login import current_user
from config import Config
from app.extensions import db, login_manager


def create_app(config_class=Config):
    # instance_relative_config=True keeps the SQLite file in an "instance" folder
    app = Flask(__name__, instance_relative_config=True)

    # 1. Load the settings from the Config class
    app.config.from_object(config_class)

    # 2. Connect the shared tools to this app
    db.init_app(app)
    login_manager.init_app(app)

    # 3. Register the controllers. Imported here (inside the function)
    #    to avoid circular imports.
    from app.controllers.auth import auth_bp
    from app.controllers.admin import admin_bp
    from app.controllers.courses import courses_bp
    from app.controllers.questions import questions_bp
    from app.controllers.quizzes import quizzes_bp
    from app.controllers.dashboard import dashboard_bp
    from app.controllers.attempts import attempts_bp
    from app.controllers.results import results_bp
    from app.controllers.stats import stats_bp

    for bp in (auth_bp, admin_bp, courses_bp,                     # Noureen
               questions_bp, quizzes_bp,                          # Nancy
               dashboard_bp, attempts_bp, results_bp, stats_bp):  # Salma
        app.register_blueprint(bp)

    @app.route("/")
    def index():
        if current_user.is_authenticated:
            if current_user.role == "student":
                return redirect(url_for("dashboard.show_dashboard"))
            if current_user.role == "instructor":
                return redirect(url_for("courses.my_courses"))
            if current_user.role == "admin":
                return redirect(url_for("admin.list_courses"))
        return render_template("index.html")
    

    # 4. Create any tables that don't exist yet.
    #    Importing the models package first lets SQLAlchemy see every Model.
    with app.app_context():
        from app import models  # noqa: F401 (imported only so tables get created)
        db.create_all()

    return app